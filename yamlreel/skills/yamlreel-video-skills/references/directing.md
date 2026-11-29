# Directing a short video

Read this before you write the treatment, and again before the critic pass. Every rule names a spec field to set and
a yamlreel command to check it. `yamlreel script spec.yaml` prints one row per scene (type, seconds, kicker, title,
caption, narration) without rendering: it is the timeline, because the spec holds every time.

## Hold rule (used by the whole skill)
**hold = max(2 s, 1 s + 0.3 s x words).** Start counting once the text is fully on screen: the last typed
character, the last staggered item. A scene's `seconds` is at least the sum of the holds of what it shows.

## Treatment template
Write `videos/<slug>/treatment.md`, at most 15 lines:
```text
IDEA: one sentence a viewer could repeat.
HOOK: the first 3 s, as it appears on screen (and what is said).
TERMS: 1-3 words the video must both say and show.
BENCHMARK: 1-2 videos or posts whose grammar you borrow (structure only, never content).
STRUCTURES: A / B / C in one line each. CHOSEN: B because ...
CONSTANT: the one layout or object that stays across beats.
HERO: the scene that carries the payoff, and its start time (60-90% of the total).
MODE: ask-first or autonomous. DECISION: ... because ... (one line per call made without asking)
BEATS: the beat script in the writing-guide.md format.
```

## FACTS.md template
Create `videos/<slug>/FACTS.md` whenever a number, comparison, or "first / best / only" appears on screen:
```text
| claim | screen text | source | quoted wording | date |
|---|---|---|---|---|
| p99 dropped by half | "-50%" | team blog post | "cut tail latency roughly in half" | 2026-03-14 |
```
No row means the number goes, or the screen says "Example data" or "Illustration".

## Principles
| # | Principle | Do in yamlreel | Check with |
|---|---|---|---|
| 1 | One idea, one sentence | The treatment's IDEA line. 15 s holds 1 idea; 30-45 s holds 1 idea and at most 3 steps; a Short is at most 60 s | `yamlreel script` read top to bottom restates the idea; the critic restates it from the stills |
| 2 | Hook readable by 3 s with the sound off | Scene 0 is a `type` line (about 50 characters at most) or a `title` (with `eyebrow`, `kicker`), 3 s at most, naming the subject in the audience's words. Frame 0 is the poster, so the hook is on it. No intro card or logo first | `poster.jpg` and the first contact still alone say what this is; no "shrunk to fit" warning on scene 0 |
| 3 | Say and show 1-3 key terms | The subject's name is in the hook. Every other term is in `narration` and spelled the same in that scene's `title`, `kicker`, `caption` or `label`. Voiced renders also list `keywords:` | `yamlreel script`: each term appears in the Narration column and in a Kicker, Title or Caption column of the same row |
| 4 | Reading time sets scene length | `seconds` covers the holds of everything shown. Defaults per type are in `writing-guide.md`. With a voice the clip stretches the scene | the seconds column of `yamlreel script`; the last still in each contact row shows the text complete |
| 5 | Cue every reveal | Give every edge, flash, step, highlighted row and motion element an explicit `at`. Voiced: `at` = 0.3 + (words before it) / 2.5 seconds, exact when `narration_words` is set. Silent: `at` follows the previous hold. At most 2 cues per beat. Nothing arrives in a scene's last second. Motion elements never rely on the default auto-stagger | stills show progress across each row; no "cue before its row" warning |
| 6 | Vary the pace | Never 3 scenes of one type in a row. Something new every 2-4 s. One acceleration (step gaps 1.0, 0.5, 0.25 s) and one breath (a held `stat`, or a quiet scene before the turn). Set `energy: low\|mid\|high`; with `music: {style: drive}` the layers follow it | type and seconds columns of `yamlreel script` |
| 7 | One constant and one hero moment at 60-90% | Keep one layout across beats (the same diagram, `transition: cut`). The hero scene starts at 60-90% of the total and carries the one loud device: a `stat` with `count: true`, a `flash`, or a motion `pop` or `pulse`. The `cta` question answers the hook | running total of `seconds` in `yamlreel script`; the critic names the constant and the hero's start |
| 8 | One accent, one meaning | Pick a theme. `accent` marks the finding or hero; `accent2` marks errors, "down" and refused. The schema allows only `accent`, `accent2`, `fg` and `muted`, so no other colour can sneak in | contact sheet: the accent shows only where its meaning applies |
| 9 | Legible on a phone | Stat values about 8 characters, bullets about 40, a `type` line about 50. Every "shrunk to fit" warning is a failure (`render.py` exits 3). In vertical, motion elements sit at `y <= 0.69` | no preview warnings; the contact still is readable when zoomed out |
| 10 | Motion with restraint | `pop` only on the payoff, at most once per scene; one `pulse` per video; exits shorter than entrances; `kicker` and labels never animate; camera zoom at most 1.1 (a focus push up to 1.35); something already moving from `at: 0` | contact stills; the critic's Look score |
| 11 | Sound accents, it does not narrate (optional) | `mix: true`, then `sfx:` cues. One meaning per sound. About half the reveals get no cue; never a whoosh on every cut. Payoff = `hush` (0.4-0.8 s), an optional `riser`, then `hit` on the payoff reveal. With a voice, put the hit in a pause | `yamlreel audit`: loudness within 2 of -14 LUFS, true peak at most -1 dBTP. Where the loudest moment falls, and silence before it, is placed, not measured |
| 12 | Tell the truth on screen | Each number, comparison, or "first / best / only" has a FACTS.md row. With no row, delete it or caption it "Example data". A `count: true` stat ends on the FACTS value. `shot` only for URLs the user supplied or local images. Two things happening together is not cause and effect | every digit in the `yamlreel script` output maps to a FACTS row |
| 13 | Escape the default | Learn the grammar of 1-2 benchmarks, not their content. Write 3 structures and kill 2. Banned: a centred title or logo as the opening, "In this video", 3 `bullets` scenes, everything fading in on auto-stagger, a generic end card | the treatment lists the benchmark, plus the two structures you dropped |

### Cue and hold in one scene (principles 4, 5)
Five words finish arriving at 0.4 s, so the hold is max(2, 1 + 0.3 x 5) = 2.5 s and the first text stays until 2.9 s; the
second text starts after that.
```yaml
- type: motion
  seconds: 7
  elements:
    - {kind: text, text: "One expiry floods the database", size: 64, y: 0.3, at: 0.4, enter: slide-up}
    - {kind: text, text: "10,000 queries", size: 90, color: accent, y: 0.5, at: 3.4, enter: pop}
```

### Payoff sound (principle 11)
```yaml
- type: stat
  value: "429"
  label: Too many requests
  seconds: 5
  sfx:
    - {at: 0.2, sound: hush, seconds: 0.6}
    - {at: 0.9, sound: riser, seconds: 0.8}
    - {at: 1.8, sound: hit, gain: 0.8}
```
`sfx:` is an error without a top-level `mix:`; add `mix: true` to the spec.

## Critic rubric
Run it once, after the first full preview, then do exactly one fix round.
- If the host has subagents, start a fresh one with no build context. Give it `contact*.png`, `poster.jpg`, the
  `yamlreel script` output, `treatment.md` and `FACTS.md`. Otherwise review yourself after re-opening `contact.png`.
1. Before reading `treatment.md`, state the video's message in one sentence from the stills and the script alone.
2. Score Hook, Clarity, Readability, Pace, Truth and Look from 1 to 5, each with a scene number.
3. List must-fix items, each with a scene number and a measurable fix ("scene 3: `seconds` 4 to 6").
4. Give a verdict: "ship" or "one more pass". The default is "one more pass".

An item is must-fix when an axis scores 2 or less, a number has no FACTS row, or the hook cannot be read.
The fix round fixes every must-fix item and any axis at 3 or below, and leaves scenes the critic praised alone. There
is no second critic. Re-preview and inspect once; if a change made things worse, revert that change. Whatever is left
goes in the report.

## Not checked by any tool
Say so in the report instead of implying a check ran.
- Rendered hook text size and contrast by 3 s.
- Where the loudest moment falls, and the silence before it (`audit` does not measure either).
- Read time against scene length (`validate` does not warn).
- Whether each key term is both said and shown (`script` has no term check).
These are candidates for future yamlreel features, not for scripts in this skill.
