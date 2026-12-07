# CLAUDE.md — working notes for Claude sessions on this project

What the project is for, what the user values, how they work, and
where things are written down. Project *state* lives in the docs
below — read them rather than asking the user to re-explain.

## What STELLAR AUDIO aims to be

A sonification of the real night sky above the listener — moon,
visible stars, cloud cover — built first for visually impaired people,
so they can experience what sighted people take in at a glance. The
goal is that a listener can *feel a difference and point out data*
("a few dim stars or a celestial ocean"), not decode a dashboard. It
should be genuinely pleasant to listen to, but beauty has to be earned
by the sky, not painted on. The Python listener is the working sound
engine for now; the Max/MSP side is paused while its collaborator is
away. It can run by day too ("pretend sun doesn't exist"). A demo for a blind/low-vision audience is upcoming
(`TODO.md` → Demo prep).

## What the user values

- **Earned, not decorative.** Richness appears only when the data is
  genuinely rare or notable (dense pristine sky → consonance; a
  notable night → more going on). See `SOUND_DESIGN.md` §4, §10.
- **Translation, not transcription.** Licence to emphasize meaning —
  e.g. new moon's cultural/calendrical weight — over 1:1 data mapping.
- **The sky as experienced.** Sonify what a ground observer actually
  perceives, not textbook facts. Orbital periods were rejected for
  planets because nobody sees a planet orbit.
- **Astronomical honesty.** The user has an astronomy background and
  will reject category errors — e.g. a song about a *star* used as a
  hook for the *moon*. Check which sky object a reference belongs to
  before proposing it.
- **Character is hard-won; protect it.** The moon voice took many
  rounds to become a presence rather than a test tone. Cues that bend
  an existing voice to carry extra meaning tend to cost character
  (the waxing/waning ornament felt "rubbery"); a separate channel is
  often preferred. Don't assume, though — ask.
- **Economy vs. richness — an open tension, held deliberately.** Every
  extra simultaneous dimension risks masking the others, and moon +
  stars already hit a perceptual ceiling. New voices are worth
  exploring but not free; don't build speculative multi-voice ideas
  without confirming scope.
- **Mono over stereo**, loosely, for now. **No altitude sonification**
  for a good while.

## How the user works

- **Converges by ear.** Decisions come from listening, and the user
  often finds the reframing question themselves ("how could you tell
  70% from either side if the pitch has drifted?"). Offer theory and
  measurement in support, give a recommendation, then let the ear
  decide.
- **Isolate first, compare when useful.** New options usually get
  heard individually first (so each verdict belongs to one idea);
  side-by-side comparisons come when the user wants them. Follow their
  lead rather than enforcing either.
- **Their verdicts are their own.** Record judgments in their words,
  and don't upgrade "set aside" to "rejected," invent a rationale they
  didn't give, or log a verdict they didn't state.
- **Small steps.** Has been burned by "jarring" overcorrection — climb
  parameters in small, deliberate increments.

## Doc map — what goes where

- `README.md` — setup, architecture, OSC reference. **The user
  maintains it; don't edit unless asked.**
- `TODO.md` — **status only**, concise: what's done, in progress,
  next; demo checklist. Pointers, not narrative.
- `SOUND_DESIGN.md` — the story of each sound: theory (consonance,
  critical bands, pitch memory) mixed *by design* with the user's
  listening judgments and how they converged ("less like a bee, more
  like an orca"). Narrative, in the user's voice — not a mechanical
  table of decisions. Not an implementation log: exact increments and
  iteration counts go to `CHANGELOG.md`.
- `DESIGN_NOTES.md` — ideas and plans not yet built or heard
  (overlay candidates, landmark motifs, planets, ensemble analysis).
  When something gets built and heard, its story moves to
  `SOUND_DESIGN.md`.
- `SCIENCE.md` — the astronomy/math in `sky_model.py`: equations,
  sources, limitations.
- `CHANGELOG.md` — dated, procedural, exhaustive for code and tests
  (exact constants, methodology, numbers) but **succinct**: doc-only
  changes get a line or two, no padding.
- `listen/LISTEN.md` — how to run and tune the Python listener, plus
  its parameter reference.
- `MAX_INTERFACE.md` — self-contained OSC handoff spec for the Max side.
- `v1_redesign.md` — **historical** v1 plan; not maintained.
- `AI_DISCLOSURE.md` — the project's AI-use statement.
- `DEMO_PREP.md` — the user's personal demo Q&A (git-ignored).

## Verification discipline — measure, don't assert

- Diagnose with real measurement before proposing a fix: FFT for
  timbre, RMS for loudness, computed beat frequencies for detuning,
  Monte Carlo for nonlinear curves.
- Verify against the *real* implementation (`AudioEngine`,
  `sky_model.py`), not a scratch reimplementation. Watch for the
  moon's own chorus beating contaminating envelope measurements —
  divide by a reference clip's envelope.
- After a fix, re-verify in the full mix (clouds + stars through the
  shared limiter), not just the isolated case.
- Clean up after every live audio/OSC test — kill processes, confirm
  ports 7400–7402 are free. The user runs live sessions alongside.

## A/B testing conventions

- Loudness-match competing candidates (RMS) before playing — never let
  one win by being louder. (Different *phases* of the same mapping keep
  their real loudness.)
- Held/static cases over sweeps when judging character — a moving
  parameter becomes its own confound.
- Real silent gaps between samples (~3s), not back-to-back.
- Render through the real engine with the venv's Python
  (`.venv/bin/python`), play with `paplay`. Playing audio for the user
  during iteration is the expected workflow.

## Privacy

Don't put identifying details about the user's collaborator (name,
institution, credentials) in any project file without explicit
permission, even if volunteered. Generic references are fine.
