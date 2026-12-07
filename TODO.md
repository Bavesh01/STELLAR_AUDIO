# TODO — status

Started Aug 6 2026. Status only — reasoning lives in `SOUND_DESIGN.md`,
ideas not yet built in `DESIGN_NOTES.md`, exact changes in `CHANGELOG.md`.
`v1_redesign.md` is the historical v1 plan.

> **v1 (as of 2026-11-20):** stellar density, cloud cover, and the
> moon's timbre are demo-ready; waxing vs. waning done (2026-12-06).
> Upcoming: a demo for a blind/low-vision audience, date
> not set — expected within a few weeks of 2026-11-17 (see
> `DEMO_PREP.md`, local only).

## v1 — information to sonify

1. **Stellar density:** How bright does the sky feel? Is it just a few dim stars in the sky or a celestial ocean full of sparkles. Can we do it based on location, and can it be implicitly affected by light pollution?

   ✅ Done — Walker's-Law darkness → limiting magnitude → real
   Hipparcos star count; one darkness-driven twinkle generator, with
   pentatonic consonance earned by density. `SCIENCE.md` §1–3,
   `SOUND_DESIGN.md` Part I.

2. **Cloud cover:** Are there clouds blocking the view? What is the realistic experience of cloud cover? It can't be linear from 0 to 100% as towards the end it feels saturated or not as much change is felt... just a heuristic.

   ✅ Done — perceptual gamma curve (`gamma = 0.55`, an ear-tuning
   constant). `SCIENCE.md` §4.

3. **Moon Illumination (with defined phases):** Can the user tell by the sound what the illumination (plus cultural moon markers--waning/waxing, quarters, halves, full/new) is by simply hearing the sound? What combination of data might achieve that.

   - ✅ Illumination → pitch (140–280Hz), chorused voice, register and
     new-moon floor tuned (`SOUND_DESIGN.md` Part II). User's
     checkpoint: "~75% there."
   - ✅ Data: `/moon/phase_index`, `/moon/waxing` sent by all senders.
   - ✅ **Waxing/waning** — faint, breathing major (waxing) / minor
     (waning) third overlay; silent near new/full. "I love it!"
     `SOUND_DESIGN.md` §16.
   - ✅ **New/full landmark motifs** — magical rising figure (full),
     grungy falling fifth (new), every 15 s, regardless of horizon.
     "I think its good." `SOUND_DESIGN.md` §17.

-- That is enough for v1, as the expectation is for the user to feel a difference and point out data --

## Demo prep

- [x] Waxing/waning settled (above)
- [ ] Fallback plan: demo mode (`demo_sender.py` + Bortle keys) if venue
      network/APIs/IP geolocation misbehave
- [ ] Proper stereo speaker; check the moon's low register in the room
- [ ] Screen-reader check of `osc_to_sound.py`'s live status line, if
      attendees will operate it
- [ ] Optional: braille/tactile legend of what each sound means
- [ ] Optional, time-boxed: planet motif sketch clips (`DESIGN_NOTES.md`)
- [ ] Tidy `SOUND_DESIGN.md` (see Process)

## Application features

- **Better sound:** Can I get good music tonality to test sonic relationships? What python libraries might allow me to achieve this?

  🟡 Stars: pentatonic quantization done (hardcoded, no library).
  Moon: no scale mapping (continuous pitch by design).

- **Live toggles:** Would I need a SITL or a basic UI that allows me to toggle the information to play such that I can isolate and study features?

  ✅ Done — `m`/`c`/`s` mutes and `d` pristine-sky override in
  `osc_to_sound.py` (terminal keys; no GUI for v1).

- **Bortle scale demo:** Can we have a slider or a toggle that shows audio quality for different Bortle classes?

  ✅ Done — keys `1`–`9` / `0` in `demo_sender.py`, spaced for evenly
  perceived steps. `listen/LISTEN.md`.

## Post-v1 (details in `DESIGN_NOTES.md`)

- ⬜ Planet motifs — back burner; optional demo sketch
- ⬜ Ensemble analysis — required before any new voice ships
- ⬜ Moon chord — parked
- ⬜ Sky scanning; deployment without Max
- ⬜ Max/MSP wiring — paused while collaborator is away (`MAX_INTERFACE.md`)
- 🚫 Altitude sonification — off the table for now

## Process

- **Tidy `SOUND_DESIGN.md` before the demo.** It holds theory *and*
  listening judgments by design (keep that voice). Trim Part II where
  it over-explains small tactical calls (e.g. the exact `0.04`
  floor-increment schedule) — granular detail belongs in
  `CHANGELOG.md`.
