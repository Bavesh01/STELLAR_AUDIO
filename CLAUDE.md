# CLAUDE.md — working notes for Claude sessions on this project

This file captures *process and style*, not project state — for what's
actually built and why, read the docs below and don't ask the user to
re-explain state that's already written down.

## Doc map — read before assuming

- `README.md` — setup, architecture, OSC address reference.
- `SCIENCE.md` — the real astronomy/math models (`sky_model.py`):
  equations, sources, known limitations.
- `PSYCHOACOUSTICS.md` — *why* specific sounds were chosen (design
  reasoning — pentatonic quantization, moon detuning, the "earned, not
  decorative" principle). User-facing; see "Doc economy" below.
- `CHANGELOG.md` — dated, procedural record of every change: exact
  constants, exact test methodology, exact numbers.
- `v1_redesign.md` — the living plan doc, status-tracked per feature.
- `TODO.md` — tracked status per top-level item, checkpoint notes.
- `MAX_INTERFACE.md` — OSC contract handoff spec for the Max/MSP
  collaborator (currently away) — self-contained.

## Doc economy — where detail belongs

`PSYCHOACOUSTICS.md`/`SCIENCE.md` are user-facing and should read as
genuine domain engagement (real grounding — critical bands, scale
theory, real astrophysics) — **not** as an implementation log.
Granular tactical detail (exact increment steps, Hz-vs-cents mechanics,
iteration counts) belongs in `CHANGELOG.md`. This was explicit,
corrected feedback (2026-09 session) after `PSYCHOACOUSTICS.md` Part II
over-explained small tactical calls as if they were design philosophy —
keep future entries in those two files proportionate to their actual
conceptual weight, even when the underlying work involved a lot of
fiddly iteration.

## Verification discipline — measure, don't assert

- Diagnose with real measurement before proposing a fix: FFT for
  timbre complaints, RMS for loudness claims, computed beat
  frequencies for detuning issues, Monte Carlo for nonlinear curves —
  not reasoning from first principles alone.
- Verify against the *real* implementation (`AudioEngine`,
  `sky_model.py` functions), not just a simplified scratch
  reimplementation, before calling something confirmed.
- After a fix, re-verify it actually holds — e.g. re-test in the full
  mix (real clouds+stars through the shared limiter), not just the
  isolated condition that prompted the fix.
- Clean up test artifacts after every live audio/OSC test — kill
  processes, confirm ports are free. The user runs live sessions
  alongside this work; don't collide with them.

## A/B testing conventions for sound-design changes

- Loudness-match candidates before playing them — never let a
  candidate win by simply being louder.
- Prefer static/held test cases over continuous sweeps when what's
  under test is timbre/character, not motion — a moving parameter
  becomes its own confound ("the speed of frequency increasing... is
  messing with my head").
- Insert real silent gaps between A/B samples, not just a print
  statement — back-to-back comparison doesn't give enough time to
  register a difference.
- Small, deliberate increments when climbing a parameter (e.g. `+0.04`
  steps) rather than big jumps — this user has been burned by
  "jarring" overcorrection before.

## Design philosophy — "earned, not decorative"

Sonic richness/complexity should be *earned* by the underlying data
being genuinely rare or notable — not applied uniformly as decoration.
See `PSYCHOACOUSTICS.md` §4 and §10. Related: "translation, not
transcription" — the project has explicit license to emphasize
meaning/significance (e.g. new moon's cultural/calendrical weight)
over literal 1:1 data transcription. This is a deliberate stance, not
a shortcut — keep new sound-design decisions consistent with it rather
than reinventing the principle per-feature.

## Economy vs. richness — an active, unresolved tension

Every additional simultaneously-mapped sonic dimension risks masking
the others, and the ensemble (moon + stars together) is already
hitting a real perceptual ceiling with relatively little going on.
Treat new sonification ideas (e.g. a "moon chord," altitude-driven
panning) as genuinely worth pursuing but not free — hold this tension
explicitly rather than adding dimensions on enthusiasm alone, and
don't build speculative multi-voice ideas from a TODO note without
confirming scope first.

## Privacy

Don't include identifying/personal details about the user's
collaborator (full name, specific institution, credentials, etc.) in
any project file without explicit permission — even when volunteered
in conversation. Generic references ("a collaborator," "the Max/MSP
side") are fine; specifics are not unless asked for directly.

## Running audio work

`listen/osc_to_sound.py` (Max-free Python listener) and
`listen/demo_sender.py` (fake data / teaching aid) are the primary
tools for auditioning sound-design changes without Max or API keys.
Real playback goes through `paplay`/`aplay` — actually playing audio
for the user during sound-design iteration is the expected workflow
here, not an edge case to avoid asking about.
