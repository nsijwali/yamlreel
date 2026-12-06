---
name: yamlreel-video-skills
description: Turn a topic into a finished short video (YouTube Shorts, Reels, TikTok vertical, landscape or square) without a video editor, by writing a YAML spec and rendering it locally with the open-source yamlreel CLI. Plans the hook, pacing and facts like a director, then checks the contact sheet. Use when the user asks to make, script or render a short video, explainer, code tip, system-design video, or project/product launch video, or mentions yamlreel. Outputs an MP4, poster, contact sheet and ready-to-paste share copy. Not for editing existing footage.
license: MIT
compatibility: Python 3.10+, yamlreel>=0.3.7 (this skill ships inside it; `yamlreel skill path`), DejaVu fonts; macOS or Linux.
---

# yamlreel-video-skills

Plan the video, write a YAML spec, render it locally with `yamlreel`, look at the contact sheet, hand back the video.
`<skill>` means the folder this file lives in. `yamlreel` means the binary that `check_setup.py` reports; if it is not
on PATH, call it by that full path.

## Modes
- **Ask-first** is the default when the user is present. Ask ONE round of at most 6 questions: the one thing the video
  must say, audience, format (default vertical), length (default 30 s), theme, voice (default none). Put the recommended
  answer first in each. Skip anything the user already said. Stop once more, for treatment approval.
- **Autonomous** applies when the user says "just make it", gives a complete brief, or is away. Decide everything, log
  `DECISION: ... because ...` lines in `treatment.md`, and list them in the report.
- Either way, ask at most one round of questions.

## Workflow
1. **Setup.** `python3 <skill>/scripts/check_setup.py`. On failure show the printed fixes. Run `--install` only with the
   user's yes. Never install fonts or system packages yourself.
2. **Intake** as in Modes.
3. **Treatment.** Write `videos/<slug>/treatment.md` from the template in `references/directing.md`: a one-line
   idea, the hook, 1-3 terms, a benchmark, 3 structures with 1 chosen, the constant and the hero moment, then the
   beat script in the `references/writing-guide.md` format. Add `videos/<slug>/FACTS.md` if any number or comparison
   appears on screen. In ask-first mode show both files and wait for a go.
4. **Outline and draft.** Write `videos/<slug>/outline.yaml`, then
   `yamlreel story videos/<slug>/outline.yaml --out videos/<slug>/spec.yaml --format <F> --theme <T> --no-lineart`.
   Pass `--force` only for files you created yourself.
5. **Edit the spec** by the principles in `references/directing.md`: hook in scene 0, an `at` cue on every reveal,
   `seconds` from the read-time rule, each term shown and said, the accent used once, the hero at 60-90%. Replace every
   `TODO`; set `meta.title/description/tags` and `music.seed`. Fields per scene: `references/scene-types.md`.
6. **Read-through.** `yamlreel script videos/<slug>/spec.yaml`. Each term is in narration and on screen, every number
   has a FACTS row, every hold meets the read-time rule.
7. **Preview.** `python3 <skill>/scripts/render.py videos/<slug>/spec.yaml --stage preview --format <F> --out videos/<slug>/out`.
   One format per call on low-memory machines. On an error fix the spec from the message and
   `references/troubleshooting.md`; retry at most 3 times, then report.
8. **Inspect (mandatory).** Open `poster.jpg` and every `contact*.png` named in the `RESULT` line with the image viewer.
   Look for overlap, clipped or shrunk text, reveals that progress across the stills, and a hook readable in the first
   still. Fix and repeat step 7, at most 3 preview loops.
9. **Critic.** One pass, then exactly one fix round, using the rubric in `references/directing.md`. Re-preview and
   inspect once. If a fix broke something, revert that change.
10. **Final.** `python3 <skill>/scripts/render.py ... --stage final` with the same arguments.
11. **Audit.** `yamlreel audit <final video.mp4>` for each final video (music is on by default). Report its `warn`
    lines. Use `references/polish.md` only when the user asks for polish.
12. **Voice**, only when the user names a local TTS server: `--voice-url`, see `references/voiceover.md`. Run
    `yamlreel check-voice` if the `[verify]` extra is installed.
13. **Report.** Paths of each `video.mp4`, `poster.jpg` and `contact*.png`; the `share-copy.txt` text; the DECISION
    lines; the weakest scene; and what was measured, what was looked at, and what was not checked (for example "loudest
    moment on the payoff: placed, not measured"). Remind the user to fact-check. Publishing is the user's job.
14. **Publishing kit**, only when the user asks for titles, thumbnails, a description or a Short cut-down: follow
    `references/publishing-kit.md`.

## render.py exit codes and RESULT
0 ok. 1 yamlreel error, timeout or OS error (stderr echoed). 2 preflight refused (the message says why). 3 preview
warnings block the final render: shorten text or move `at` cues; use `--allow-warnings` only if the user accepts.
4 bad arguments (for example `--contact-frames` outside 1-8). The last stdout line is `RESULT {json}` with every output
path, also on refusals. A log is written to `<out>/render-log.txt`.

## Defaults and facts
Themes: editorial, midnight, studio, sumi, washi
- `midnight` is the default: dark, sans-serif. `studio` is dark indigo with a cyan accent and suits Shorts.
- `sumi` is dark ink; `washi` is warm paper (use it for scannable grids); `editorial` is cream with serif headings.
- Formats: `vertical` (1080x1920, default), `landscape`, `square`. Render vertical only unless asked.
- Renders use `--no-voice` (music only). Subtitles and narration do not show in no-voice renders; that is expected.
- Pass `--no-lineart` to `yamlreel story` unless the user has `yamlreel[capture]` and a Chromium: without it the
  hook scene falls back to typed text with a warning, and `render.py` exits 3.
- Output goes to `<out>/{preview,final}/<format>/`; always pass `--out videos/<slug>/out` so projects never share one.
- Keep `music.seed` fixed (for example 7). Do not add `watermark` unless the user asks.
- On an 8 GB machine render one format per call, preview first, and keep videos under about 45 s.
- Examples to copy from: `examples/*.yaml`.

## References
| File | Read it when |
|---|---|
| `references/directing.md` | writing the treatment, editing the spec, running the critic |
| `references/writing-guide.md` | writing the beat script, outline, hook and end card |
| `references/scene-types.md` | choosing scene types and their fields; themes, music, `mix` and `sfx` |
| `references/polish.md` | the user asks for sound effects, louder audio or a loop check |
| `references/voiceover.md` | the user wants a spoken voice |
| `references/troubleshooting.md` | a command fails or a warning blocks the render |
| `references/publishing-kit.md` | the user wants titles, thumbnails, a description, tags, chapters or a Short cut from a longer video |
| `references/sources.md` | you need the credits and licence for the directing principles |

## Safety rules
- Never put secrets, tokens, `.env` contents, internal hostnames or personal/customer data in a spec: they are burned
  into frames and `share-copy.txt`. Code examples use placeholders.
- Read and write only inside the user's project folder; put images next to the spec. Never add `--allow-path` or
  `--allow-private-hosts` unless the user explicitly asks, naming the folder.
- Voice only with a local TTS server the user names; narration text is sent to it. Never a remote URL.
- Never install system packages, fonts or Python packages, run `yamlreel skill install --force`, or edit
  `~/.config/yamlreel/config.yaml`, without the user's yes.
- `shot` scenes: only public https URLs the user supplied, or local images in the project.
- Never upload or publish the result.
