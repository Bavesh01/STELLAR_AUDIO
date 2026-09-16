# AI Disclosure — STELLAR AUDIO

## What this is

STELLAR AUDIO turns real-time astronomical and weather data — moon
phase, cloud cover, and how many stars would actually be visible from
a given location — into a generative audio experience, built primarily
for visually impaired users to experience the night sky by ear. It
pulls genuinely live data (real moon position from an astronomy API,
real cloud cover from a weather API, real star visibility computed
against the actual Hipparcos star catalog of ~118,000 cataloged stars)
and turns it into sound through a set of hand-designed synthesis and
mapping rules, refined over an extended, iterative development process.

## Disclosure statement

Generative AI (Claude, by Anthropic) was used substantially during
development — primarily to write and edit code, run tests, and
implement decisions that were directed, evaluated, and approved by a
human throughout. This should be read plainly as real, substantial AI
involvement in *how the project was built*, not downplayed.

**One distinction matters most for this disclosure, and is worth
stating precisely: the final artwork — the audio someone actually
hears — is not AI-generated.** It is produced at runtime by
conventional digital signal processing (sine-wave synthesis, filters,
noise generation) written in Python, driven by real external data. No
generative model produces, was fine-tuned on, or otherwise outputs any
part of the audio itself. AI was a tool used to help *write the code
that performs this synthesis* during development; it plays no role
when the program actually runs and produces sound. That is a
meaningfully different situation than submitting AI-generated media
with light editing, which this is not.

## How the work actually happened

The core creative concept, the project's existing architecture, and
prior implementation work predate the AI-assisted phase of this
project. From there, development proceeded as an extended,
back-and-forth collaboration — not a single prompt producing a
finished result, and not autonomous AI work reviewed after the fact.
A representative cycle looked like:

1. A creative or design question is raised (by the human) — e.g.
   "the moon reads as electronic, not like a moon," or "clouds should
   actually obscure the moon and stars, not just play alongside them."
2. Candidate approaches are proposed and built as small, disposable
   test scripts, not committed to the real project.
3. Candidates are measured before being trusted — FFT analysis,
   loudness (RMS) matching so no option wins an A/B by simply being
   louder, computed beat frequencies, Monte Carlo simulation of
   nonlinear curves — and then actually listened to.
4. The human judges the result by ear and makes the call: keep,
   reject, or iterate. Several ideas that were technically sound were
   rejected on judgment alone — e.g. a synthesis technique that
   "solved" a stated problem was dropped because its underlying
   randomness would have made it an unreliable carrier of meaning, a
   judgment about *legibility*, not correctness.
5. Only decisions that survive that process get implemented in the
   real codebase, then documented.

This cycle repeated many times over the course of the project across
every major feature — the star density model, cloud-cover shaping, and
especially the moon voice, which went through multiple rounds of
listening-driven revision (detuning amount and mechanism, register,
amplitude, and eventually cloud occlusion) before reaching its current
form.

## Division of labor

**Human — creative direction and final judgment on everything that
matters to how the piece feels and what it claims to represent:**
- The original concept and purpose: sonifying the sky for visually
  impaired users.
- Every design-philosophy decision — e.g. that sonic complexity should
  be *earned* by genuinely rare or notable real conditions rather than
  applied uniformly as decoration; that new moon carries real
  cultural/calendrical significance worth preserving, not just a light
  level to represent literally.
- All final creative/perceptual judgment calls — what a given sound
  should evoke, whether a candidate "worked," when a change went too
  far or not far enough. Concretely: rejecting several register options
  as "siren/alarm territory," choosing a specific detuning character
  described as "less like a bee, more like an orca," catching a subtle
  perceptual nonlinearity in a tuning ladder before it was measured,
  independently reasoning through why a proposed sonification
  mechanism would be perceptually unreliable.
- Product and scope decisions — what belongs in this version of the
  project, what's explicitly deferred, and when a feature was judged
  "good enough" to stop refining.
- Real technical understanding brought to the collaboration
  independent of AI assistance — including networking/protocol
  tradeoffs, version control, and the astronomy concepts the project
  is built on.

**AI (Claude) — implementation, technical execution, and
documentation, always in service of human-directed decisions:**
- Writing and editing the majority of the project's code.
- Technical diagnosis before proposing fixes (e.g. using FFT analysis
  to confirm a "buzzing" complaint wasn't caused by distortion before
  looking elsewhere for the cause).
- Building disposable test harnesses to let ideas be judged by ear
  under fair, controlled conditions (loudness-matched, isolated
  variables) rather than on assumption.
- Implementing and iterating on the resulting synthesis/mapping logic
  based on direct feedback.
- Finding and fixing several pre-existing bugs as a byproduct of
  careful implementation work, not through dedicated bug-hunting.
- Writing the project's technical documentation.

## How quality was maintained

Two habits, applied consistently, are what actually produced the
quality bar this project holds to, more than any single tool or
technique:

- **Nothing was accepted on reasoning alone if it could be measured or
  heard instead.** Audio claims were checked against real
  measurements; sound-design claims were checked by actually listening
  to loudness-matched, isolated comparisons before any change was
  kept.
- **Human judgment was the actual gate, every time.** The AI proposed,
  measured, and implemented; it did not get final say on whether
  something was good. Several technically-working ideas were dropped
  specifically because a human ear caught something a measurement
  wouldn't have.

## Summary

This project reflects substantial, real AI involvement in its
construction — primarily as a coding and technical-implementation
collaborator — alongside human authorship of its concept, design
philosophy, and every creative judgment about what the final piece
should actually sound like and represent. The artwork itself — the
audio a listener hears — is produced by ordinary code, not by a
generative model, at the moment it plays.

---

*Written 2026-09-14. This document itself — like the rest of the
project — was drafted by Claude, in response to a prompt from its
human collaborator.*
