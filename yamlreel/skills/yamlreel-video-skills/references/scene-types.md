# Scene types

Every scene is one `- type: <name>` item in `scenes:`. Each `## <type>` section below has a snippet that
`tests/test_skill_bundle.py` validates, so copy it. Unknown keys are errors, and the error lists the allowed ones.

## Common fields
Every scene takes `type`, `seconds`, and optionally `caption` (lower third), `narration` (a string, or `false` for
silent), `step` (badge label), `transition`, `energy` (`low|mid|high`: how many music layers play) and `sfx` (needs a
top-level `mix:`, see Spec-level keys). Data scenes (`bullets`, `code`, `diagram`, `table`, `array`, `meter`, `grid`,
`tree`, `timeline`) also take `kicker`, a tag of up to 48 characters such as `"01 / THE BURST"` above the title; a
`title` scene has `eyebrow` instead. For voiced renders there is also `subtitles` (bool), `keywords` (words to highlight
in the subtitles), `narration_words` (path to a JSON file of `{word, start, end}` entries) and `narration_audio` (path
to a .wav file); keep both files next to the spec. `bullets`, `table`, `array` and `tree` reveal their items with
`stagger` (seconds between items).

## title
Eyebrow, title, subtitle and URL easing in line by line. Fields: `title`, `eyebrow`, `subtitle`, `url`.
```yaml
- type: title
  eyebrow: System design in under a minute
  title: Cache stampede
  subtitle: One expiry, ten thousand queries.
  seconds: 3
```

## type
One line typed out with a cursor: the hook. Field: `text` (keep under about 50 characters).
```yaml
- type: type
  text: What is a cache stampede?
  seconds: 3
```

## bullets
Points that appear one at a time. Fields: `title`, `items` (short), `stagger` (0.1-3 s between bullets).
```yaml
- type: bullets
  title: The fix
  items: [Let one request rebuild the key, Serve stale while it refreshes, Add jitter to every TTL]
  stagger: 1.2
  seconds: 8
```

## code
Code typed on screen. Fields: `code`, `highlight` (1-based line numbers), `title` (file name). Use placeholders only.
```yaml
- type: code
  title: lock.py
  code: |
    def get(key):
        value = cache.get(key)
        return value or rebuild(key)
  highlight: [3]
  caption: One request rebuilds.
  seconds: 7
```

## stat
One big number or phrase. Fields: `value`, `label`, `eyebrow`, `count` (`true` counts up; `value` must hold one
number). Keep `value` short (about 8 characters) or it shrinks and warns.
```yaml
- type: stat
  eyebrow: Result
  value: "10,000"
  label: queries per expiry
  count: true
  seconds: 4
```

## table
Rows appear one by one; optional scan bar, highlighted row and ticking counter. Fields: `title`, `columns` (1-6),
`rows` (1-12, one cell per column, cells up to 40 chars), `stagger`, `reveal: all`, `scan`, `highlight`, `counter`.
```yaml
- type: table
  title: users
  columns: [id, name]
  rows:
    - [1, Ada]
    - [2, Lin]
    - [3, Kim]
  stagger: 0.4
  scan: {at: 1.5, per_row: 0.3, stop: 2, color: accent}
  highlight: [{row: 2, at: 2.6, text: found, color: accent2}]
  seconds: 6
```

## array
One row of cells with sorted inserts, pushes, pops, marks and a window. Fields: `title`, `items` (0-12), `steps`
(up to 40; each has `at` and one of `insert`, `push`, `pop: front|back`, `mark: [idx]`, `window: [a, b]`,
`unmark: true`).
```yaml
- type: array
  title: A job queue
  items: [job1, job2]
  steps:
    - {at: 1.0, push: job3}
    - {at: 2.0, pop: front}
    - {at: 3.0, window: [0, 1], text: next up}
  seconds: 5
```

## meter
A level that fills and drains: `bucket`, `bar` or `slots` (slots: capacity up to 20). Fields: `title`, `shape`
(default bucket), `capacity` (required), `start` (0..capacity), `unit`, `in_label` (drops fall in while it rises),
`out_label` (drops leave while it falls), `steps` (each has `at`, `level` in 0..capacity, optional `seconds` for the
move, `text`, `color`). Keep the unit short ("M rows", not "million rows"): a long readout wraps.
```yaml
- type: meter
  title: Token bucket
  shape: bucket
  capacity: 10
  start: 10
  unit: tokens
  in_label: refill 1 per second
  steps:
    - {at: 1.0, level: 4, seconds: 0.8, text: "burst of 6"}
    - {at: 4.0, level: 10, seconds: 4}
  seconds: 9
```

## tree
Top-down tree laid out automatically (up to 31 nodes, 5 levels, 6 children each). Fields: `title`, `nodes` (each
`id`, `label`, `parent`, optional `at`; the first node is the root and parents come first), `path` (each `at`,
`nodes` to light up hop by hop, `text`).
```yaml
- type: tree
  title: Finding key 75
  nodes:
    - {id: root, label: "40"}
    - {id: left, label: "20", parent: root}
    - {id: right, label: "60 80", parent: root}
    - {id: leaf, label: "65 75", parent: right}
  path:
    - {at: 3.0, nodes: [root, right, leaf], text: "2 hops"}
  seconds: 8
```

## timeline
Events on an axis with a sliding window and a live "N in window" count. Fields: `title`, `axis` (`from`, `to`,
`unit`, `ticks` = label spacing), `events` (up to 60; each `x` inside the axis, `at`, optional `label`, `color`),
`window` (each `at`, `range: [lo, hi]` inside the axis, `text`), `count: true`.
```yaml
- type: timeline
  title: Requests in the last 60 s
  axis: {from: 0, to: 120, unit: s, ticks: 20}
  count: true
  events:
    - {x: 5, at: 0.4}
    - {x: 52, at: 1.0, label: burst, color: accent}
    - {x: 96, at: 1.5}
  window:
    - {at: 2.0, range: [0, 60], text: "first 60 s"}
    - {at: 5.0, range: [40, 100], text: slides}
  seconds: 8
```

## cta
End card: question bubble, up to 4 lettered answers, pulsing prompt. Fields: `question` (required), `answers`,
`prompt`.
```yaml
- type: cta
  question: Which strategy do you use?
  answers: [Round robin, Least connections, Something else]
  prompt: Answer in the comments
  seconds: 6
```

## diagram
Boxes and arrows appearing in order. `nodes`: `id, label, kind (client|service|cache|db), x, y, vx, vy, at`
(x/y are 0-1 fractions; `vx`/`vy` override them in vertical frames). `edges`: `from, to, label, bad, dashed, at,
color`. `flash`: `node, at, text, color`. Do not draw two labelled edges on the same path (labels overlap).
```yaml
- type: diagram
  title: One hot key
  nodes:
    - {id: users, label: Users, kind: client, x: 0.15, y: 0.46, vx: 0.4, vy: 0.2}
    - {id: cache, label: Cache, kind: cache, x: 0.5, y: 0.46, vx: 0.4, vy: 0.4}
    - {id: db, label: Database, kind: db, x: 0.85, y: 0.46, vx: 0.4, vy: 0.6}
  edges:
    - {from: users, to: cache, label: GET}
    - {from: cache, to: db, label: miss, bad: true, at: 3.0}
  flash:
    - {node: db, at: 4.0, text: overloaded}
  seconds: 7
```

## shot
A screenshot of a public https URL or a local image next to the spec, with a slow camera move. A URL needs
`pip install "yamlreel[capture]"` and `playwright install chromium`, which this skill does not set up: prefer local
images. Fields: `source`, `title`, `fit: cover|card`, `zoom: [from, to]`, `focus: [x, y]` (fractions of the
source image, `[0, 0]` = top-left; the point the camera moves toward, which matters only once `zoom` is above 1), `focus_to: [x, y]` (where the focus drifts to by the end).
```yaml
- type: shot
  source: https://example.com
  fit: card
  zoom: [1.0, 1.06]
  focus: [0.45, 0.25]
  seconds: 5
```
- Keep the move subtle: `zoom` ends at 1.08 or less on screenshots of pages and apps, and starts at 1.0. Measure
  `focus` on the source image (not on the rendered frame) at the thing the narration names, so the zoom moves toward
  it and never crops it off. A move nobody notices is right.
- Use `fit: card` for UI and app screenshots (the whole image stays visible); `fit: cover` only for photos whose edges
  carry nothing.
- A full web page is unreadable in vertical. Crop the image to the part that matters before rendering, or show the
  facts as a big-type image made for the frame (name, one number, one line) and keep the page for landscape.
- Open every image before rendering. Dark screenshots (dark mode, dim photos, device screens) read darker in the frame: brighten
  them first, and keep the original next to the edited copy.

## grid
A matrix of cells (`#` foreground, `.` card, `o` accent) that is revealed, stained, loses cells and gets them back, with
a status line and outlines. Fields: `title`, `kicker`, `cells` (1-33 equal-length rows; **quote every row that starts
with `#`**), `seed`, `steps` (up to 40, in time order; each has `at` and exactly one of `reveal: sweep|pop`,
`stain: [row, col]` with `radius`, `clear_stain`, `lose`, `recover`, `status`, `outline: [r0, c0, r1, c1]`, `unmark`,
`fail`). Steps are replayed at load, so recovering cells that are not lost is an error.
```yaml
- type: grid
  title: One stain, still readable
  cells: ["#.#.#", ".#.#.", "#.o.#", ".#.#.", "#.#.#"]
  steps:
    - {at: 0.3, reveal: sweep, seconds: 1}
    - {at: 2.0, stain: [2, 2], radius: 1.5, seconds: 1}
    - {at: 3.5, clear_stain: true}
    - {at: 4.5, recover: all}
    - {at: 6.0, status: Recovered, color: accent}
  seconds: 8
```

## lineart
An ink-on-paper scene: `kind: presenter` (default) has a figure walk in and point at a hook line; `kind: carry` has one
figure per item carry data to a drum. Fields: `kind`, `text` (presenter), `items` (carry, 1-6). It needs
`yamlreel[capture]` and a Chromium, Chrome or Edge. Without one the scene is drawn as a typed line, the preview warns
and `render.py` exits 3, so this skill passes `--no-lineart` to `yamlreel story` and does not write `lineart` scenes
unless the user has the browser set up.
```yaml
- type: lineart
  kind: carry
  items: [Users, Orders, Payments]
```

## motion
Text, rectangles, circles, arrows, paths and groups that enter, move, pulse and exit, drawn natively with no browser.
Fields: `elements` (up to 60), `title`, `stagger`, `flash`, `camera`, `quality`. An element has a `kind`, `x`/`y` (frame
fractions of its centre; `vx`/`vy` for vertical), `at` (seconds in the scene; always set it, the default auto-stagger
is hard to cue), `enter` (`none|fade|slide-up|slide-down|slide-left|slide-right|pop|draw`), `emphasis`, `end`/`exit` and
`moves`. In vertical keep every element at `y <= 0.69`, clear of the Shorts buttons.
```yaml
- type: motion
  title: A cache hit
  elements:
    - {id: card, kind: rect, w: 640, h: 140, y: 0.4, at: 0.4, enter: slide-up}
    - {kind: text, text: "HIT in 0.3 ms", color: accent, y: 0.4, at: 0.4, enter: slide-up}
    - {kind: text, text: "Stop guessing.", size: 90, y: 0.6, at: 1.4, split: words, stagger: 0.12, enter: pop}
  flash: [{node: card, at: 2.4, text: found, color: accent}]
  sfx:
    - {at: 0.4, sound: pop}
  seconds: 5
```

## Spec-level keys
Top-level keys of the spec, outside `scenes:`. `yamlreel story` writes most of them for you.

Themes: editorial, midnight, studio, sumi, washi
- `midnight`: dark, sans-serif. The skill's default.
- `studio`: dark indigo gradient, cyan accent, red `accent2`. A polished look for Shorts.
- `sumi`: dark ink, restrained.
- `washi`: warm paper. Use it when cells or code must look printed (for example a scannable QR grid).
- `editorial`: cream paper, ink black, burnt-orange accent, serif headings. Keep the accent for large text.
- A custom theme keeps one theme's fonts and changes its colours. Name it under `themes:`, set `extends`, then select
  it with `theme:`. Keep a series (part 1, part 2) on the same custom theme so the videos match.
  ```yaml
  themes:
    series: {extends: studio, bg: "#0b1220", fg: "#e8eef8", muted: "#8c9bb4", accent: "#4f9dff", accent2: "#ffc457"}
  theme: series
  scenes:
    - {type: type, text: Part two, seconds: 3}
  ```

Music styles: ambient, drive, koto, lofi, none, piano, pulse
- Set it with `music: {style: lofi, seed: 7}`. A fixed `seed` keeps renders identical. `none` is silent.
- `drive` and `lofi` add or drop layers by scene `energy`; `koto` ignores it.

`mix:` turns on a mastered audio path (loudness target, true-peak limiter). It is required for `sfx:`, which gives a
scene timed sound cues: `at` (seconds from the scene start), `sound` and optional `gain`, `pitch` and `seconds`. The
`sound` names are `click`, `pop`, `tick`, `thud`, `riser`, `hit`, `ding`, `drip`, `whoosh`, `swell`, `stinger`,
`deny`, `hush` (the music drops out), `creak`, `spark`, `scribble`, `shutter`, `zip` and `chime`. The mix path takes
videos of at most 600 s. Other keys: `meta` (`title`, `description`, `tags`), `formats`, `transition`, `watermark`,
`voiceover`, `subtitles`.
```yaml
theme: studio
formats: [vertical]
meta:
  title: A tiny sound-designed card
  tags: [demo]
music: {style: drive, seed: 7}
mix: true
scenes:
  - type: motion
    seconds: 6
    energy: high
    elements:
      - {kind: text, text: "429", size: 160, color: accent2, y: 0.4, at: 3.0, enter: pop}
    sfx:
      - {at: 2.2, sound: hush, seconds: 0.6}
      - {at: 3.0, sound: hit, gain: 0.8}
```
