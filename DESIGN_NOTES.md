# DESIGN_NOTES.md — ideas and plans not yet built or heard

Forward-looking design material: candidate approaches, open design
questions, and sketches for later features. Nothing here is a spec.
Once something is built and heard, its story moves to
`SOUND_DESIGN.md` and its status lives in `TODO.md`.

Two standing constraints apply to everything below:

- **Economy.** Every simultaneously mapped dimension risks masking the
  others, and moon + stars together already hit a perceptual ceiling
  with relatively little going on. New voices must be sparse, rare, or
  replace something — not stack.
- **The sky as experienced.** Sonify what a ground observer actually
  perceives, not textbook facts (no orbital periods; no altitude for
  now — see below).

---

## Moon

### Overlay channel for waxing/waning

Built and heard 2026-12-06: the faint major/minor third — story in
`SOUND_DESIGN.md` §16. The other shapes below are not being pursued
for direction; the short figure is reserved for the new/full landmark
motifs (user's call). Original candidates, kept for reference:

- **A companion that does the moving** — a faint tone above the moon
  that leans or drifts up (waxing) or down (waning), so the gesture
  the ornament carried happens on a different voice.
- **A short directional figure** — a sparse 2–3-note figure every so
  often, rising for waxing, falling for waning; earcon-like, silent
  most of the time.
- **A faint major vs. minor third** — *built*, see above.

### Landmark motifs for new and full moon

Built and heard 2026-12-06 — story in `SOUND_DESIGN.md` §17 (magical
rising figure for full, grungy falling fifth for new; ±1.5-day
windows; every 15 s; play regardless of horizon). Still open: keeping
them distinct from future planet motifs (see Planets, Ensemble).

### Reference tone (fallback idea)

A faint new-moon-pitch tone (140Hz) under the moon. The mapping's
ratio to it is `1 + illumination`: 25% = major third, 50% = fifth,
100% = octave. Faded in only where it sounds clean: beating below
~10% illumination, roughness ~10–30%, smooth above ~30–35%. An octave
overtone on the reference would beat slowly against a near-full moon
(~3Hz at 98%) — possibly a feature (beats stilling as full arrives),
possibly mud against the chorus. Costs a continuous voice.

### Moon chord (parked)

Should the moon graduate from one chorused voice to 2–3 distinct
pitches, each carrying different information? A real architectural
change, not an extension of the chorus — and it cuts against economy.
Parked for real composition judgment.

### Altitude — off the table for now

Decided 2026-11-17: no altitude sonification "for a good while," for
the moon or planets. Above/below horizon stays the only position data.

---

## Planets (post-v1)

Each naked-eye planet (Mercury, Venus, Mars, Jupiter, Saturn) gets a
short, recognizable motif that sings every ~5–10s — **only while
above the horizon tonight**, the layer's only live data. A night with
two planets up is richer than one with none because the sky genuinely
is. Uranus/Neptune stay silent (not naked-eye). Positions are already
computable offline from the DE421 ephemeris `sky_model.py` loads; the
overhead is composition, not data.

- **Recurrence by a hand-chosen ordering, not orbital periods** — a
  ground observer never perceives a planet orbiting. A fixed ranking
  (e.g. Mercury ~5× as often as Jupiter) gives order with musically
  chosen ratios, and avoids encoding live brightness (judged not worth
  the overhead).
- **Overlap is the exciting part:** shared scale (e.g. the stars'
  pentatonic) so any coincidence is consonant; separated registers;
  interlocking rhythms; mismatched recurrence lengths so alignments
  drift (cf. Eno, *Music for Airports*). A real conjunction could be
  the "earned" moment motifs align.
- **Telling a ranked set apart** is a real psychoacoustic question:
  earcon research (Brewster — rhythm and timbre separate motifs better
  than melody alone), stream segregation (Bregman — overlapping motifs
  need register/timbre/tempo difference to stay separate), and ordinal
  cues (pitch height, tempo, density) that might carry the ranking.
- **Risks:** sine motifs in 350–900Hz would blur into the
  pentatonic-leaning star blips — needs its own register/timbre.
  Overlap reintroduces masking (see Ensemble analysis).
- **References:** Kepler, *Harmonices Mundi* (1619) — the original
  "music of the spheres." Holst's *The Planets* for character, not
  material.
- **Plan (2026-11-19):** back burner. If time allows before the demo,
  time-box a sketch — 2–3 motifs (e.g. Venus/Jupiter/Saturn) plus one
  overlap, as standalone clips outside `osc_to_sound.py`, played as a
  "what's next" preview to gather reactions. The real layer is a few
  months out.

---

## Ensemble analysis (post-v1)

Nearly all tuning so far was done voice by voice, with only a light
loudness check of the full mix. Judging musicality or subtle changes
with moon and stars together is already hard. Needs a dedicated look
at masking, register conflicts, and how much simultaneous information
a listener can track — before any new voice (overlay, landmarks,
planets) ships.

The thirds overlay and landmark motifs shipped (2026-12-06) with
full-mix level/limiter checks and full-mix listening only — this
dedicated analysis still hasn't been done. User, on hearing the full
mix with motifs: "A bit fully populated now, and I'll have to adjust
once planets come about but that's a different battle."

---

## Further out

- **Sky scanning** — a mode to traverse patches of sky alongside the
  ambient view, to hear constellations, planets, or find the Milky Way.
- **Deployment without Max** — possibly a website.
- **Local moon-phase fallback** — `sky_model.py` already loads DE421,
  which can compute phase/illumination offline; would remove the
  AstronomyAPI dependency for phase and could resolve the
  phase/illumination mismatch noted in `SCIENCE.md` §5.
