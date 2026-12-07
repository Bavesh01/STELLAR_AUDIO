#!/usr/bin/env python3
"""
osc_to_sound.py — a Max-free ear for StarGazer, scoped to the three
v1 signals: stellar density, moon illumination/phase, and perceived
cloud cover (see ../TODO.md, ../v1_redesign.md). Also keeps time-of-
day (`/time/is_night`, `/time/night_depth`) since it gates when the
moon voice is audible, which is meaningfully part of "moon" rather
than a separate concern.

Listens on the same two OSC/UDP ports the Max patch (Stargazer.maxpat)
listens on:

    7400  moon / clouds / time
    7401  stars (just /stars/darkness — see below)

...and turns the incoming values into a small live soundscape, streamed
straight to the system audio device. No Max/MSP required.

Run ONE of these at a time on ports 7400/7401 (they can't both bind the
same UDP port): either Max, or this script.

Sound design (deliberately simple — see LISTEN.md for how to change it):
  - Moon   -> a soft sine drone. Pitch rises with illumination, fades
              out when the moon is below the horizon, gets a volume
              boost at night.
  - Clouds -> a filtered noise bed. `/clouds/density_perceptual` sets
              both loudness and how muffled/dull it sounds (more cloud
              = duller, like a blanket over the sky).
  - Stars  -> short decaying "twinkle" blips from a single generator,
              not one per star (there's no per-star data here at all —
              see README.md's "why not 12 stars" note). Both how often
              a blip fires and how many can sound at once scale with
              `/stars/darkness`, so a light-polluted sky feels sparse
              and a pristine one feels busy — not just quieter.

Usage:
    python listen/osc_to_sound.py
    python listen/osc_to_sound.py --moon-port 7400 --star-port 7401

Live toggles while running (interactive terminal only): press
m / c / s to mute/un-mute moon / clouds / stars, or d to override
`/stars/darkness` to a pristine 1.0 — a quick "what would this sound
like without light pollution" A/B for a demo.
"""

import argparse
import math
import select
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import List

import numpy as np
from pythonosc import udp_client
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer

SAMPLE_RATE = 44100
BLOCK_SIZE = 1024

# The star-twinkle generator's simultaneous-grain ceiling scales
# between these two across the darkness 0..1 range (see
# AudioEngine.render_block) — a light-polluted sky can only ever have
# a couple of things twinkling at once, a pristine one can layer many
# more. Ear-tuning constants, not measured — adjust and listen.
MIN_GRAINS = 2
MAX_GRAINS = 10

# /stars/darkness is already a log-compressed proxy for skyglow (see
# sky_model.estimate_darkness) — real visible-star counts differ by
# ~47x between a light-polluted and a pristine location (measured:
# ~224 in urban Tokyo vs ~10,608 in rural Wyoming, via
# sky_model.visible_stars()). Mapping darkness *linearly* into audible
# density flattens exactly that non-linearity back out — a light
# sky and a dark one end up sounding only modestly different instead
# of dramatically so. This curve exponentiates darkness before it's
# used, so most of the audible change happens in the last stretch
# toward truly dark, matching the real relationship instead of a
# straight line. K is picked so density_curve(1.0) == 1.0 exactly;
# raising it makes the "not much happens until near-pristine" effect
# more pronounced.
DARKNESS_CURVE_K = 4.5  # ln(47) ≈ 3.85, rounded up a bit for headroom


def _density_curve(darkness: float) -> float:
    """0..1 in, 0..1 out, convex — see DARKNESS_CURVE_K above."""
    return (math.exp(DARKNESS_CURVE_K * darkness) - 1.0) / (math.exp(DARKNESS_CURVE_K) - 1.0)


# ============================================================
#  Star pitch — consonance earned by density, not applied uniformly
# ============================================================
# See SOUND_DESIGN.md for the full design rationale. Short version:
# random overlapping frequencies only risk audible dissonance where
# grains actually overlap — which, by construction above, only happens
# as density rises (a light-polluted sky's blips are ~2.5s apart, too
# sparse to ever clash regardless of pitch). So rather than quantizing
# every grain to a scale unconditionally, quantization *strength* itself
# scales with density: fully free/continuous on a sparse night (nothing
# there to clash with anyway, and nothing artificially prettied), fully
# snapped to a consonant scale on a dense one (where it's actually
# audible, and where the payoff — real harmonic richness — is earned by
# genuinely rare, good conditions rather than applied as a constant coat
# of paint). Each grain still independently rolls a random pitch either
# way; only how far it's allowed to stray from the scale changes.
STAR_SCALE_ROOT_HZ = 350.0
STAR_SCALE_MAX_HZ = 900.0
# Major pentatonic degrees (root, +2, +4, +7, +9 semitones) — the major
# scale with its two dissonance-prone degrees (4th, 7th) removed, so
# *any* two notes drawn from it combine consonantly. See
# SOUND_DESIGN.md for why this specific scale.
STAR_SCALE_SEMITONE_STEPS = [0, 2, 4, 7, 9]


def _build_pentatonic_scale(root_hz: float, max_hz: float) -> list:
    scale = []
    octave = 0
    while True:
        added = False
        for step in STAR_SCALE_SEMITONE_STEPS:
            freq = root_hz * (2.0 ** ((step + 12 * octave) / 12.0))
            if freq > max_hz:
                continue
            scale.append(freq)
            added = True
        if not added:
            break
        octave += 1
    return scale


STAR_PENTATONIC_SCALE = _build_pentatonic_scale(STAR_SCALE_ROOT_HZ, STAR_SCALE_MAX_HZ)
_STAR_SCALE_LOG2 = [math.log2(f) for f in STAR_PENTATONIC_SCALE]


def _quantize_toward_scale(freq_hz: float, strength: float) -> float:
    """Pull freq_hz toward its nearest note in STAR_PENTATONIC_SCALE, in
    log-frequency (perceptual pitch, not raw Hz) space, by `strength`
    (0 = unchanged/fully random, 1 = exactly on the nearest scale note).
    """
    if strength <= 0.0:
        return freq_hz
    log_f = math.log2(freq_hz)
    nearest_log = min(_STAR_SCALE_LOG2, key=lambda lf: abs(lf - log_f))
    blended_log = log_f + (nearest_log - log_f) * strength
    return 2.0 ** blended_log


# ============================================================
#  Shared state — written by the OSC callbacks, read by the
#  audio engine. Protected by one lock; blocks are ~23ms so
#  contention is a non-issue.
# ============================================================
@dataclass
class State:
    lock: threading.Lock = field(default_factory=threading.Lock)

    moon_illumination: float = 0.3
    moon_above_horizon: int = 0
    # 1 = waxing, 0 = waning (sky_model.moon_phase_info). Read by the
    # direction overlay (MOON_THIRD_*).
    moon_waxing: int = 1

    # Sent by Main.py/stargazer.py's v1 cloud-perceptual shaping
    # (sky_model.perceived_cloud_cover). Both real entry points and
    # demo_sender.py always send this directly now, so there's no
    # raw-density fallback here — just the one number.
    clouds_density_perceptual: float = 0.0

    time_night_depth: float = 0.0
    time_is_night: int = 0

    # Sent by the v1 stellar-density pipeline (sky_model.estimate_darkness):
    # 0 = light-polluted, 1 = pristine dark sky. Defaults to a neutral
    # 0.5 so twinkle density looks reasonable before any message arrives.
    stars_darkness: float = 0.5

    # Live toggles — see keyboard_listener().
    mute_moon: bool = False
    mute_clouds: bool = False
    mute_stars: bool = False
    # Overrides stars_darkness to 1.0 (pristine) regardless of what's
    # actually arriving — a live "what would this sound like without
    # light pollution" A/B, not a mute.
    dark_sky_override: bool = False

    # Timestamp of the last *any* recognized OSC message, for staleness
    # detection — see STALE_AFTER_SECONDS below. Not touched by mute/
    # override toggles, only by actual incoming data.
    last_message_time: float = field(default_factory=time.time)


STATE = State()

# UDP has no concept of "the sender disconnected" — killing Main.py or
# demo_sender.py (e.g. Ctrl+C) doesn't tell this process anything; it
# just silently stops receiving, and the audio engine happily keeps
# rendering forever from whatever STATE it last had. This is purely an
# *awareness* mechanism (surfaced in the status line below), not a
# behavior change — audio keeps playing on stale data either way, you
# just get told about it now.
#
# /time/* is the one signal both Main.py (every 1s) and demo_sender.py
# (every 0.1s) send continuously regardless of their other data's
# update cadence — real Main.py's moon/clouds/stars only refresh every
# 5 minutes by design, so *those* can't be used as the liveness signal
# without false-flagging every quiet stretch between updates as "dead".
# 5s is generous versus both senders' actual tick rate, tight enough to
# catch a killed process within a few seconds.
STALE_AFTER_SECONDS = 5.0


# ============================================================
#  OSC handlers
#  Address scheme matches Main.py / stargazer.py / Stargazer.maxpat.
# ============================================================
def handle_moon(address, *args):
    leaf = address.rsplit("/", 1)[-1]
    with STATE.lock:
        STATE.last_message_time = time.time()
        if leaf == "illumination":
            STATE.moon_illumination = float(args[0])
        elif leaf == "above_horizon":
            STATE.moon_above_horizon = int(args[0])
        elif leaf == "waxing":
            STATE.moon_waxing = int(args[0])


def handle_clouds(address, *args):
    leaf = address.rsplit("/", 1)[-1]
    with STATE.lock:
        STATE.last_message_time = time.time()
        if leaf == "density_perceptual":
            STATE.clouds_density_perceptual = float(args[0])


def handle_time(address, *args):
    leaf = address.rsplit("/", 1)[-1]
    with STATE.lock:
        STATE.last_message_time = time.time()
        if leaf == "night_depth":
            STATE.time_night_depth = float(args[0])
        elif leaf == "is_night":
            STATE.time_is_night = int(args[0])


def handle_stars(address, *args):
    # Just /stars/darkness in this scoped-down demo — no per-star
    # tracking (see the module docstring / README.md).
    leaf = address.rsplit("/", 1)[-1]
    with STATE.lock:
        STATE.last_message_time = time.time()
        if leaf == "darkness":
            STATE.stars_darkness = float(args[0])


def build_dispatcher() -> Dispatcher:
    d = Dispatcher()
    d.map("/moon/*", handle_moon)
    d.map("/clouds/*", handle_clouds)
    d.map("/time/*", handle_time)
    d.map("/stars/*", handle_stars)
    d.set_default_handler(lambda addr, *a: None)  # ignore anything unmapped
    return d


# Main.py listens here for a "someone just started, please refresh"
# ping (see Main.py's CONTROL_PORT/handle_refresh_request) and replies
# immediately with its cached darkness/moon state — instant, instead
# of waiting up to Main.py's normal 5-minute cycle for a listener that
# started independently after Main.py was already running (the common
# case once actively iterating, e.g. restarting this script to hear a
# code change). Not needed against demo_sender.py — it sends
# continuously anyway, there's nothing to "miss".
MAIN_CONTROL_PORT = 7402
# A few retries, not one — covers the (rarer, but real) case of this
# script and Main.py cold-starting at roughly the same moment, where
# Main.py's own control server might not be bound yet for the first
# instant or two (it does a real network location lookup before
# getting there). Pure fire-and-forget: if Main.py isn't running at
# all, these just go nowhere, silently, no worse than before this
# existed — the ⚠ STALE indicator (see status_watcher) still covers
# that case on its own.
REFRESH_REQUEST_RETRY_DELAYS = [0.0, 2.0, 5.0]  # seconds after this script starts


def request_refresh():
    client = udp_client.SimpleUDPClient("127.0.0.1", MAIN_CONTROL_PORT)

    def _send_after(delay):
        if delay > 0:
            time.sleep(delay)
        try:
            client.send_message("/request/refresh", 1)
        except OSError:
            pass  # nothing listening yet/at all — fine, fire-and-forget

    for delay in REFRESH_REQUEST_RETRY_DELAYS:
        threading.Thread(target=_send_after, args=(delay,), daemon=True).start()


def start_server(port: int) -> ThreadingOSCUDPServer:
    server = ThreadingOSCUDPServer(("0.0.0.0", port), build_dispatcher())
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server


# ============================================================
#  Live toggles — mute moon/clouds/stars, or force a pristine-sky
#  A/B, while it's playing. Reads raw keypresses (no Enter needed)
#  via POSIX cbreak mode; silently disables itself if stdin isn't an
#  interactive terminal (e.g. piped/redirected input) rather than
#  erroring out.
# ============================================================
TOGGLE_KEYS = {
    "m": "mute_moon",
    "c": "mute_clouds",
    "s": "mute_stars",
    "d": "dark_sky_override",
}
TOGGLE_HELP = "m=moon  c=clouds  s=stars  d=pristine-sky override"


def _print_toggle_status():
    with STATE.lock:
        mute_moon = STATE.mute_moon
        mute_clouds = STATE.mute_clouds
        mute_stars = STATE.mute_stars
        dark_sky_override = STATE.dark_sky_override
        raw_darkness = STATE.stars_darkness
        last_message_time = STATE.last_message_time
    # For m/c/s the flag is "mute_*" — True means audibly OFF, so the
    # label is the flag's negation. For d ("dark_sky_override") True
    # genuinely means the override is ON/active, so it's shown as-is.
    parts = [
        f"m={'off' if mute_moon else 'ON'}",
        f"c={'off' if mute_clouds else 'ON'}",
        f"s={'off' if mute_stars else 'ON'}",
        f"d={'ON' if dark_sky_override else 'off'}",
    ]
    effective_darkness = 1.0 if dark_sky_override else raw_darkness
    darkness_note = f"darkness in use for stars: {effective_darkness:.2f}"
    if dark_sky_override:
        darkness_note += f"  (real incoming value: {raw_darkness:.2f} — overridden)"
    print(f"[toggle] {'  '.join(parts)}   {darkness_note}")
    print(f"         ({TOGGLE_HELP})")
    age = time.time() - last_message_time
    if age > STALE_AFTER_SECONDS:
        print(f"         ⚠ STALE — no OSC data received in {age:.0f}s. "
              f"Audio is still playing, but from frozen/last-known values — "
              f"the sender (Main.py/stargazer.py/demo_sender.py) has likely "
              f"stopped or been killed.")


def _status_snapshot():
    with STATE.lock:
        stale = (time.time() - STATE.last_message_time) > STALE_AFTER_SECONDS
        return (
            STATE.mute_moon, STATE.mute_clouds, STATE.mute_stars,
            STATE.dark_sky_override,
            round(STATE.stars_darkness, 2),
            stale,
        )


def status_watcher():
    """Auto-reprints the toggle/darkness line whenever it actually
    changes — from a toggle key, or just from new OSC data arriving
    (e.g. picking up the real darkness value within ~0.2s of startup,
    replacing the 0.5 placeholder default) — instead of only on
    keypress, so a stale snapshot never lingers on screen."""
    last = _status_snapshot()
    _print_toggle_status()
    while True:
        time.sleep(0.2)
        snap = _status_snapshot()
        if snap != last:
            _print_toggle_status()
            last = snap


def keyboard_listener():
    try:
        import termios
        import tty
    except ImportError:
        print("[toggle] Not available on this platform (needs a POSIX tty). Skipping.")
        return

    if not sys.stdin.isatty():
        print("[toggle] stdin isn't an interactive terminal — live toggle keys disabled.")
        return

    print(f"[toggle] Live toggles ready — {TOGGLE_HELP}")
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            ready, _, _ = select.select([sys.stdin], [], [], 0.2)
            if not ready:
                continue
            ch = sys.stdin.read(1).lower()
            attr = TOGGLE_KEYS.get(ch)
            if attr is None:
                continue
            with STATE.lock:
                setattr(STATE, attr, not getattr(STATE, attr))
            _print_toggle_status()
    except Exception as e:
        print(f"[toggle] Stopped ({e}).")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


# ============================================================
#  Audio engine
# ============================================================
class Grain:
    """One decaying sine 'twinkle' blip."""

    __slots__ = ("phase", "freq", "pan", "tau", "age", "life")

    def __init__(self, freq: float, pan: float, tau: float, life: float):
        self.phase = 0.0
        self.freq = freq
        self.pan = pan
        self.tau = tau
        self.age = 0.0
        self.life = life


# ============================================================
#  Moon voice — detuned/chorused, register-independent beat
# ============================================================
# See SOUND_DESIGN.md for the full design journey. Short version: a
# single bare sine + phase-locked octave overtone read as "electronic"
# regardless of register — confirmed by A/B: shifting the whole
# 140-280Hz range up didn't change the complaint. Fixed by chorusing —
# 3 slightly detuned copies of the fundamental (+overtone) instead of
# one — the same mechanism that makes a choir sound like more than one
# voice, versus a perfectly pure/static tone reading as synthetic.
#
# Detune is in fixed Hz, not cents: a cents-based version was tried
# first and produced a beat rate that DOUBLED between new moon (140Hz)
# and full moon (280Hz) for the same cents value (measured
# 0.73Hz -> 1.46Hz) — matching direct feedback that full moon
# specifically sounded "less ok"/more wobbly than new/half. Constant Hz
# keeps the beat rate ~the same regardless of register (0.8Hz
# steady-state, ~1.2Hz worst-case, everywhere in 140-280Hz).
MOON_DETUNE_BASE_HZ = [-0.4, 0.0, 0.4]           # side voices' fixed offset from the fundamental
MOON_DETUNE_DRIFT_HZ = [0.2, 0.0, 0.2]           # +/- range of a slow wobble on top of the base offset
MOON_DETUNE_DRIFT_PERIOD_S = [11.0, 1.0, 13.0]   # deliberately mismatched periods, so the two sides'
                                                   # drift never locks into one repeating beat pattern
MOON_DETUNE_WEIGHTS = [0.5, 1.0, 0.5]
# Detuned voices partially cancel instead of fully reinforcing (that's
# inherent to chorus — near-unison, not unison) — without this, the
# detuned voice measured ~39% quieter than a single voice at the same
# amplitude target, an unfair "sounds thinner" bias that was really
# just "is quieter." Numerically converged (ratio of measured RMS, 6
# iterations) to match a plain single voice's loudness.
MOON_DETUNE_GAIN_CORRECTION = 1.6674
# Amplitude floor at illumination=0 (true new moon). Was 0.10, raised
# to 0.26, then 0.30 — still audibility-limited at 0.26 ("struggling to
# hear it"). See CHANGELOG.md for the full incremental-listening trail
# behind both rounds.
MOON_AMPLITUDE_FLOOR = 0.30

# Waxing/waning overlay — "faint major vs. minor third" (SOUND_DESIGN.md
# Part III). A separate faint voice a third above the moon, two octaves
# up so it clears the moon (<=560Hz incl. overtone) and mostly the stars
# (350-900Hz): moon x5 = major third (waxing), moon x4.8 = minor third
# (waning). Shimmered, breathing, heard only through a soft reverb. The
# moon voice itself is untouched; the overlay scales with the moon's
# amplitude, so it follows moon mute / below-horizon silence.
MOON_THIRD_OVERLAY_ENABLED = True
MOON_THIRD_RATIO_WAXING = 5.0    # 2 octaves + major third (5:4)
MOON_THIRD_RATIO_WANING = 4.8    # 2 octaves + minor third (6:5)
MOON_THIRD_LEVEL = 0.15          # relative to the moon's amplitude (~-16dB)
# Periodic breathing so the third isn't a constant presence: raised-
# cosine fade in, hold, fade out, then silence for the rest of the cycle.
MOON_THIRD_FADE_IN_S = 3.5
MOON_THIRD_HOLD_S = 1.0
MOON_THIRD_FADE_OUT_S = 3.5
MOON_THIRD_CYCLE_S = 14.0        # so 6s of silence per cycle
# Silent while the moon *looks* new or full (direction is meaningless
# there, and those nights are reserved for landmark motifs): +-1.5 days
# of the ~12.2deg/day elongation, then back to full strength by +-2.5
# days. Illumination = (1 - cos(elongation)) / 2.
MOON_THIRD_SILENT_BELOW = 0.0253  # ~1.5 days from new
MOON_THIRD_FULL_FROM = 0.0691     # ~2.5 days from new
MOON_THIRD_FULL_UNTIL = 0.9309    # ~2.5 days from full
MOON_THIRD_SILENT_ABOVE = 0.9747  # ~1.5 days from full
# Shimmer: the moon's fixed-Hz detune is ~0.7 cents at 1kHz — glassy,
# near-pure. Instead, 5 voices a few cents apart (uneven, so no single
# regular beat), each drifting slowly on its own period. On its own
# this beat faster (2-9Hz); the reverb below is what smooths it.
MOON_THIRD_SHIMMER_CENTS = [-7.0, -3.0, 0.0, 4.0, 8.0]
MOON_THIRD_SHIMMER_DRIFT_CENTS = [2.0, 1.5, 0.0, 1.5, 2.0]
MOON_THIRD_SHIMMER_PERIOD_S = [7.0, 13.0, 1.0, 17.0, 19.0]
MOON_THIRD_SHIMMER_WEIGHTS = [0.6, 0.8, 1.0, 0.8, 0.6]
# Distance: a soft mono reverb on the overlay only (the moon stays dry).
# Summing many delayed copies smooths the overlay's chorus beating into
# a haze and blurs its fades, without touching pitch, so the third's
# major/minor quality survives. (Widening the chorus instead was
# measured first: it only made the beating faster, not smoother.)
MOON_THIRD_REVERB_RT60_S = 2.5   # time for the tail to fall 60dB
MOON_THIRD_REVERB_PREDELAY_S = 0.03
MOON_THIRD_REVERB_WET = 1.0      # reverb only: any dry+wet mix comb-filters a steady tone
# RMS-matched (12s envelope) to the 3-voice+reverb version at 50%, then
# -3dB, then -4dB more by ear (2026-12-06): peaks ~36dB under the moon.
MOON_THIRD_REVERB_GAIN = 0.5757


def _third_envelope(t_s: np.ndarray) -> np.ndarray:
    """0..1 breathing envelope for the direction overlay at times t_s."""
    c = np.mod(t_s, MOON_THIRD_CYCLE_S)
    up_end = MOON_THIRD_FADE_IN_S
    hold_end = up_end + MOON_THIRD_HOLD_S
    down_end = hold_end + MOON_THIRD_FADE_OUT_S
    env = np.zeros_like(c)
    up = c < up_end
    env[up] = 0.5 - 0.5 * np.cos(np.pi * c[up] / MOON_THIRD_FADE_IN_S)
    env[(c >= up_end) & (c < hold_end)] = 1.0
    down = (c >= hold_end) & (c < down_end)
    env[down] = 0.5 + 0.5 * np.cos(np.pi * (c[down] - hold_end) / MOON_THIRD_FADE_OUT_S)
    return env


def _third_phase_gate(illumination: float) -> float:
    """0 near new/full moon, 1 in between, raised-cosine edges."""
    def ramp(x):
        x = min(1.0, max(0.0, x))
        return 0.5 - 0.5 * math.cos(math.pi * x)
    up = ramp((illumination - MOON_THIRD_SILENT_BELOW) / (MOON_THIRD_FULL_FROM - MOON_THIRD_SILENT_BELOW))
    down = ramp((MOON_THIRD_SILENT_ABOVE - illumination) / (MOON_THIRD_SILENT_ABOVE - MOON_THIRD_FULL_UNTIL))
    return up * down


class _PartitionedReverb:
    """Mono convolution reverb, uniformly partitioned to the engine's
    block size so each block costs one FFT pair plus a multiply-add."""

    def __init__(self, block: int, rt60_s: float, predelay_s: float, seed: int = 7):
        rng = np.random.default_rng(seed)  # fixed, so renders repeat
        n_ir = int((rt60_s + predelay_s) * SAMPLE_RATE)
        tt = np.arange(n_ir) / SAMPLE_RATE
        ir = rng.standard_normal(n_ir) * np.exp(-6.91 * (tt - predelay_s) / rt60_s)
        ir[tt < predelay_s] = 0.0
        # Raw decaying noise has a ragged frequency response (measured
        # ~40dB of peaks/notches over 650-1450Hz), which played the
        # waxing and waning thirds at accidentally different levels
        # (6-11dB apart). Iteratively flatten the magnitude response
        # (keep phase, re-impose predelay); 8 rounds -> ~0.3dB typical.
        n_fft = 1 << int(np.ceil(np.log2(2 * n_ir)))
        for _ in range(8):
            spec = np.fft.rfft(ir, n_fft)
            ir = np.fft.irfft(spec / np.maximum(np.abs(spec), 1e-12), n_fft)[:n_ir]
            ir[tt < predelay_s] = 0.0
        ir /= np.sqrt(np.sum(ir ** 2))  # unit energy: steady tone keeps ~its level
        self.block = block
        n_parts = -(-n_ir // block)
        ir = np.pad(ir, (0, n_parts * block - n_ir)).reshape(n_parts, block)
        self.ir_spectra = np.fft.rfft(ir, n=2 * block, axis=1)
        self.input_spectra = np.zeros_like(self.ir_spectra)  # frequency-domain delay line
        self.prev_block = np.zeros(block)

    def process(self, x: np.ndarray) -> np.ndarray:
        if len(x) != self.block:
            raise ValueError("reverb expects exactly one engine block")
        self.input_spectra = np.roll(self.input_spectra, 1, axis=0)
        self.input_spectra[0] = np.fft.rfft(np.concatenate([self.prev_block, x]))
        self.prev_block = x.copy()
        y = np.fft.irfft(np.sum(self.input_spectra * self.ir_spectra, axis=0))
        return y[self.block:]


# ============================================================
#  New/full moon landmark motifs
# ============================================================
# Short note figures marking the nights the moon looks new or full —
# the same windows where the thirds overlay is silent. Calendar
# landmarks, so they play regardless of the horizon (a new moon is
# never up at night; it still marks the start of the lunar month).
# Fixed pitches: full moon (280Hz) is exactly an octave above new moon
# (140Hz), so both build on MOON_MOTIF_ROOT_HZ, the moon's pitch class
# in the overlay's register (free while the overlay is silent).
#   Full: "magical" — rising root/major third/fifth, unfolding (gaps
#     widen), each note shimmered like the overlay, faint octave
#     sparkle, mostly reverb.
#   New: "grungy" — falling fifth an octave lower (840 -> 560Hz),
#     saw-like, saturated, +-7Hz roughness, gritty attack, low-passed,
#     drier.
MOON_MOTIF_ENABLED = True
MOON_MOTIF_ROOT_HZ = 1120.0
MOON_MOTIF_FIRST_DELAY_S = 2.0   # after entering a new/full window
MOON_MOTIF_REPEAT_S = 15.0
# Each calibrated so the motif's first 1.5s come out at -26dB RMS in the
# engine's output (sketch level, by ear 2026-12-06); see CHANGELOG.
MOON_MOTIF_FULL_GAIN = 0.04391
MOON_MOTIF_NEW_GAIN = 0.04120


def _motif_lowpass(x: np.ndarray, fc: float) -> np.ndarray:
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SAMPLE_RATE)
    return np.fft.irfft(X / (1 + (f / fc) ** 2), len(x))


def _motif_magical_note(f: float, dur: float = 4.0) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE)) / SAMPLE_RATE
    env = (1 - np.exp(-t / 0.06)) * np.exp(-t / 2.2)
    x = np.zeros_like(t)
    for c, w, ph in zip([-7, -3, 0, 4, 8], [0.6, 0.8, 1.0, 0.8, 0.6], [0, 1.3, 2.9, 4.1, 5.6]):
        fc = f * 2 ** (c / 1200)
        x += w * (np.sin(2 * np.pi * fc * t + ph)
                  + 0.12 * np.sin(2 * np.pi * 2 * fc * t + ph) * np.exp(-t / 0.9))
    return x * env


def _motif_grungy_note(f: float, rng, dur: float = 3.0) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE)) / SAMPLE_RATE
    env = (1 - np.exp(-t / 0.03)) * np.exp(-t / 1.4)
    x = np.zeros_like(t)
    for d in (-7.0, 7.0):                      # +-7Hz copies -> ~14Hz roughness
        for k in range(1, 9):
            x += np.sin(2 * np.pi * k * (f + d) * t) / k   # saw-like
    x = np.tanh(3.0 * x / np.abs(x).max())     # saturation
    x += 0.15 * rng.standard_normal(len(t)) * np.exp(-t / 0.25)  # grit
    return _motif_lowpass(x, 1800.0) * env


def _build_motif(kind: str) -> np.ndarray:
    """Render one motif (dry figure + flattened reverb) once, at startup."""
    root = MOON_MOTIF_ROOT_HZ
    if kind == "full":
        notes, wet_mix = [(0.0, root), (0.55, root * 5 / 4), (1.25, root * 3 / 2)], 0.8
        make = _motif_magical_note
    else:
        rng = np.random.default_rng(11)  # own stream: never disturbs the stars'
        notes, wet_mix = [(0.0, root * 3 / 4), (0.8, root / 2)], 0.4
        make = lambda f: _motif_grungy_note(f, rng)
    n = int((max(o for o, _ in notes) + 4.0) * SAMPLE_RATE)
    dry = np.zeros(n)

    def add(figure, maker, scale=1.0):
        for o, f in figure:
            y = maker(f)
            i = int(o * SAMPLE_RATE)
            L = min(len(y), n - i)
            dry[i:i + L] += scale * y[:L]

    add(notes, make)
    if kind == "full":  # faint octave sparkle
        add([(o, f * 2) for o, f in notes], _motif_magical_note, 0.18)
    dry /= np.abs(dry).max()
    total = int(np.ceil((n + 3 * SAMPLE_RATE) / BLOCK_SIZE)) * BLOCK_SIZE
    pad = np.zeros(total)
    pad[:n] = dry
    rv = _PartitionedReverb(BLOCK_SIZE, MOON_THIRD_REVERB_RT60_S, MOON_THIRD_REVERB_PREDELAY_S)
    wet = np.concatenate([rv.process(pad[i:i + BLOCK_SIZE]) for i in range(0, total, BLOCK_SIZE)])
    wet *= np.sqrt(np.mean(pad ** 2)) / np.sqrt(np.mean(wet ** 2))  # equal energy before mixing
    out = (1 - wet_mix) * pad + wet_mix * wet
    return out / np.sqrt(np.mean(out[: int(1.5 * SAMPLE_RATE)] ** 2))  # unit RMS, first 1.5s


def _moon_motif_window(illumination: float):
    if illumination < MOON_THIRD_SILENT_BELOW:
        return "new"
    if illumination > MOON_THIRD_SILENT_ABOVE:
        return "full"
    return None


class AudioEngine:
    def __init__(self):
        self.moon_voice_phases = [0.0, 0.0, 0.0]  # one running phase per detuned voice
        # direction overlay (experimental); spread start phases so the
        # shimmer voices don't all start in step
        self.third_voice_phases = [0.0, 1.3, 2.9, 4.1, 5.6]
        self.third_gate = 0.0  # smoothed _third_phase_gate
        # Landmark motifs: built once; playing voices are [buffer, position].
        self.motif_buffers = (
            {"full": _build_motif("full") * MOON_MOTIF_FULL_GAIN,
             "new": _build_motif("new") * MOON_MOTIF_NEW_GAIN}
            if MOON_MOTIF_ENABLED else {}
        )
        self.motif_window = None
        self.motif_next_t = 0.0
        self.motif_voices = []
        self.third_reverb = _PartitionedReverb(
            BLOCK_SIZE, MOON_THIRD_REVERB_RT60_S, MOON_THIRD_REVERB_PREDELAY_S
        )
        self.moon_drift_tt = 0.0  # separate clock driving the detune-drift LFOs
        self.moon_amp = 0.0
        self.noise_amp = 0.0
        self.grains: List[Grain] = []
        self._last_twinkle = 0.0
        self._t = 0.0  # running time, seconds

    def render_block(self, n: int) -> np.ndarray:
        dt_block = n / SAMPLE_RATE
        self._t += dt_block

        with STATE.lock:
            illumination = STATE.moon_illumination
            above_horizon = STATE.moon_above_horizon
            waxing = STATE.moon_waxing
            clouds_perceptual = STATE.clouds_density_perceptual
            darkness = STATE.stars_darkness
            night_depth = STATE.time_night_depth
            is_night = STATE.time_is_night
            mute_moon = STATE.mute_moon
            mute_clouds = STATE.mute_clouds
            mute_stars = STATE.mute_stars
            dark_sky_override = STATE.dark_sky_override

        if dark_sky_override:
            darkness = 1.0

        t = np.arange(n) / SAMPLE_RATE

        # --- Moon: 3-voice detuned drone (see MOON_DETUNE_* above) ---
        moon_base_freq = 140.0 + illumination * 140.0  # 140-280 Hz
        night_boost = 0.5 + 0.5 * (night_depth if is_night else 0.15)
        moon_target = (MOON_AMPLITUDE_FLOOR + 0.16 * illumination) * (1.0 if above_horizon else 0.0) * night_boost
        if mute_moon:
            moon_target = 0.0
        self.moon_amp += (moon_target - self.moon_amp) * 0.15  # smooth toward target
        moon_weight_sum = sum(MOON_DETUNE_WEIGHTS)
        moon_wave = np.zeros(n)
        for v in range(3):
            drift = MOON_DETUNE_DRIFT_HZ[v] * math.sin(
                2 * math.pi * self.moon_drift_tt / MOON_DETUNE_DRIFT_PERIOD_S[v]
            )
            freq = moon_base_freq + MOON_DETUNE_BASE_HZ[v] + drift
            fundamental = np.sin(self.moon_voice_phases[v] + 2 * math.pi * freq * t)
            overtone = np.sin(2 * self.moon_voice_phases[v] + 2 * math.pi * (2 * freq) * t)
            moon_wave += MOON_DETUNE_WEIGHTS[v] * (fundamental + 0.2 * overtone)
            self.moon_voice_phases[v] = (
                self.moon_voice_phases[v] + 2 * math.pi * freq * dt_block
            ) % (2 * math.pi)
        moon_wave = (moon_wave / moon_weight_sum) * self.moon_amp * MOON_DETUNE_GAIN_CORRECTION

        # --- Moon direction overlay (see MOON_THIRD_*) ---
        if MOON_THIRD_OVERLAY_ENABLED:
            # smoothed so a phase jump (e.g. demo mode) fades, never clicks
            self.third_gate += (_third_phase_gate(illumination) - self.third_gate) * 0.05
            ratio = MOON_THIRD_RATIO_WAXING if waxing else MOON_THIRD_RATIO_WANING
            third_wave = np.zeros(n)
            for v in range(len(MOON_THIRD_SHIMMER_CENTS)):
                cents = MOON_THIRD_SHIMMER_CENTS[v] + MOON_THIRD_SHIMMER_DRIFT_CENTS[v] * math.sin(
                    2 * math.pi * self.moon_drift_tt / MOON_THIRD_SHIMMER_PERIOD_S[v]
                )
                freq = moon_base_freq * ratio * 2 ** (cents / 1200.0)
                third_wave += MOON_THIRD_SHIMMER_WEIGHTS[v] * np.sin(
                    self.third_voice_phases[v] + 2 * math.pi * freq * t
                )
                self.third_voice_phases[v] = (
                    self.third_voice_phases[v] + 2 * math.pi * freq * dt_block
                ) % (2 * math.pi)
            # self._t was already advanced past this block, so step back
            # to the block's first sample for the envelope clock.
            env = _third_envelope(self._t - dt_block + t)
            third_dry = (third_wave / sum(MOON_THIRD_SHIMMER_WEIGHTS)) * env * self.third_gate * self.moon_amp * (
                MOON_DETUNE_GAIN_CORRECTION * MOON_THIRD_LEVEL
            )
            third_wet = self.third_reverb.process(third_dry)
            moon_wave = moon_wave + MOON_THIRD_REVERB_GAIN * (
                (1.0 - MOON_THIRD_REVERB_WET) * third_dry + MOON_THIRD_REVERB_WET * third_wet
            )
        self.moon_drift_tt += dt_block

        # --- Clouds: filtered noise bed ---
        # Perceptual cloud density sets both loudness and how
        # muffled/dull the noise sounds (more cloud = duller, like a
        # blanket over the sky) — no wind in this scoped-down demo, so
        # there's no separate pan source; centered.
        effective_clouds = 0.0 if mute_clouds else clouds_perceptual
        # The 0.03 base floor is a deliberate "never fully silent"
        # ambient texture — but it must still go to zero when muted,
        # or "mute" doesn't actually mean silent.
        noise_target = 0.0 if mute_clouds else (0.03 + 0.4 * effective_clouds)
        self.noise_amp += (noise_target - self.noise_amp) * 0.1
        raw = np.random.randn(n)
        kernel_len = max(1, int(30 * effective_clouds))  # more cloud = more muffled
        if kernel_len > 1:
            kernel = np.ones(kernel_len) / kernel_len
            raw = np.convolve(raw, kernel, mode="same")
        noise = raw * self.noise_amp
        noise_l = noise * math.sqrt(0.5)
        noise_r = noise * math.sqrt(0.5)

        # --- Stars: one darkness-driven twinkle generator ---
        # No per-star data here at all (see module docstring). Density
        # scales the *gap between blips*, not just the odds of one
        # firing — a fixed cooldown puts a hard ceiling on how sparse
        # this can ever sound (life/cooldown bounds average grains
        # alive regardless of trigger_prob), which is what made the
        # first version of this curve barely audible despite the
        # exponential shaping. At density=0 blips are ~2.5s apart
        # (long silences, matching "a few dim stars"); at density=1
        # they're ~0.08s apart with a 0.5s life, so several overlap at
        # once ("a celestial ocean full of sparkles").
        density = 0.0 if mute_stars else _density_curve(darkness)
        cooldown = 2.5 - (2.5 - 0.08) * density
        trigger_prob = 0.15 + 0.7 * density
        max_grains = max(1, round(MIN_GRAINS + (MAX_GRAINS - MIN_GRAINS) * density))
        # `not mute_stars` has to gate this explicitly — density==0
        # still leaves trigger_prob at its 0.15 floor and max_grains
        # at MIN_GRAINS==2, both > 0, so without this, new blips kept
        # firing (audibly) even while "muted".
        if (
            not mute_stars
            and self._t - self._last_twinkle > cooldown
            and len(self.grains) < max_grains
        ):
            if np.random.random() < trigger_prob:
                freq_raw = float(np.random.uniform(350.0, 900.0))
                # Quantization strength = density: consonance is earned
                # by density, not applied unconditionally — see
                # SOUND_DESIGN.md.
                freq = _quantize_toward_scale(freq_raw, strength=density)
                pan = float(np.random.uniform(-1.0, 1.0))
                self.grains.append(Grain(freq=freq, pan=pan, tau=0.18, life=0.5))
                self._last_twinkle = self._t

        star_l = np.zeros(n)
        star_r = np.zeros(n)
        alive_grains = []
        for g in self.grains:
            env = np.exp(-(g.age + t) / g.tau)
            wave = np.sin(g.phase + 2 * math.pi * g.freq * t) * env * 0.25
            gp = max(-1.0, min(1.0, g.pan))
            star_l += wave * math.sqrt((1 - gp) / 2)
            star_r += wave * math.sqrt((1 + gp) / 2)
            g.phase = (g.phase + 2 * math.pi * g.freq * dt_block) % (2 * math.pi)
            g.age += dt_block
            if g.age < g.life:
                alive_grains.append(g)
        self.grains = alive_grains
        if mute_stars:
            # Also cut any grain that was already ringing out when
            # mute was pressed, instead of letting its up-to-0.5s
            # decay tail leak through.
            star_l[:] = 0.0
            star_r[:] = 0.0

        # --- New/full landmark motifs (see MOON_MOTIF_*) ---
        if MOON_MOTIF_ENABLED:
            window = _moon_motif_window(illumination)
            if window != self.motif_window:
                self.motif_window = window
                self.motif_next_t = self._t + MOON_MOTIF_FIRST_DELAY_S
            if window is not None and self._t >= self.motif_next_t:
                self.motif_voices.append([self.motif_buffers[window], 0])
                self.motif_next_t += MOON_MOTIF_REPEAT_S
            motif_wave = np.zeros(n)
            still_playing = []
            for voice in self.motif_voices:  # a started motif always finishes
                buf, pos = voice
                L = min(n, len(buf) - pos)
                motif_wave[:L] += buf[pos:pos + L]
                voice[1] = pos + L
                if voice[1] < len(buf):
                    still_playing.append(voice)
            self.motif_voices = still_playing
            if mute_moon:
                motif_wave[:] = 0.0
            moon_wave = moon_wave + motif_wave

        left = moon_wave + noise_l + star_l
        right = moon_wave + noise_r + star_r
        stereo = np.stack([left, right], axis=1)
        stereo = np.tanh(stereo * 1.3)  # gentle soft-clip / limiter
        return stereo


# ============================================================
#  Playback: stream raw PCM to the system audio player.
#  Avoids needing PortAudio/sounddevice — just paplay or aplay.
# ============================================================
def find_player():
    if shutil.which("paplay"):
        return ["paplay", "--raw", "--format=s16le", f"--rate={SAMPLE_RATE}", "--channels=2"]
    if shutil.which("aplay"):
        return ["aplay", "-q", "-f", "S16_LE", "-r", str(SAMPLE_RATE), "-c", "2"]
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--moon-port", type=int, default=7400)
    parser.add_argument("--star-port", type=int, default=7401)
    args = parser.parse_args()

    player_cmd = find_player()
    if player_cmd is None:
        print("No audio player found (need 'paplay' or 'aplay' on PATH). Aborting.")
        sys.exit(1)

    print(f"[listen] OSC servers: moon/clouds/time on :{args.moon_port}, "
          f"stars (darkness only) on :{args.star_port}")
    print(f"[listen] Audio out via: {' '.join(player_cmd)}")
    print("[listen] Ctrl+C to stop. (Don't run Max on the same ports at the same time.)")

    start_server(args.moon_port)
    start_server(args.star_port)
    threading.Thread(target=keyboard_listener, daemon=True).start()
    threading.Thread(target=status_watcher, daemon=True).start()
    request_refresh()  # ask Main.py (if it's running) for an immediate resend

    proc = subprocess.Popen(player_cmd, stdin=subprocess.PIPE)
    engine = AudioEngine()
    try:
        while True:
            block = engine.render_block(BLOCK_SIZE)
            pcm16 = (block * 32767).astype(np.int16)
            proc.stdin.write(pcm16.tobytes())
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    finally:
        print("\n[listen] Stopping.")
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.terminate()


if __name__ == "__main__":
    main()
