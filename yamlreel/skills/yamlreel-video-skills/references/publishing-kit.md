# Publishing kit (optional)

Use this when the user wants the video ready to upload: titles, thumbnails, description, tags, chapters, or a Short cut
from a longer video. Writing the kit is fine; uploading or publishing stays the user's job.

## Folder
Keep the hand-off folder simple. Specs, images and renders stay in the project folder.
```
<slug>/
  video.mp4            # polished main video
  short.mp4            # optional cut-down Short
  thumbnail-A.png      # 2-3 thumbnails for YouTube's "Test & compare"
  thumbnail-B.png
  thumbnail-C.png
  short-thumbnail.png  # optional
  script.md            # everything to paste, in one file
```

## script.md
One file, in this order:
1. **Titles:** three for the main video, one marked recommended, each paired with a thumbnail (A with 1, B with 2,
   C with 3). Three for the Short (a Short cannot A/B test its title).
2. **Description**, in a code block ready to paste (see below).
3. **Tags:** comma-separated phrases people actually search, from broad to exact names; 500 characters in total at
   most (YouTube's limit for the tags field).
4. **Pinned comment:** the end-card question again, with its options.
5. **Narration table:** section, on-screen text, voice line, taken from the spec.
6. The same for the Short: titles, description, tags, narration table, and "link the main video as the Short's
   Related video".

## Titles and thumbnails
- A title is under about 70 characters, front-loads the subject, and promises what the video shows. Numbers in the
  title must be true and dated in the description.
- Each thumbnail tests one different idea (a big number, a bold claim, a list), not one design in new colours. Its text
  is 2-5 words, matches its paired title, and stays readable at phone size.
- A series keeps one thumbnail style and adds a part badge.

## Description (search)
- Lines 1-2 carry the search phrases: what it is, who it is for, and the 3-5 phrases a viewer would type. Search and the
  preview weigh these lines most.
- Write the phrases as normal sentences. Every phrase describes something the video shows; no keyword lists, no
  phrases the video does not cover.
- If the video covers several items (tools, places, products), give each one line: its name, a short description
  that uses its search words, and its link on its own line.
- Then chapters, the honesty notes (what was tried, what was not, dates of changing numbers, any safety line), and 3-7
  hashtags at the end (`#shorts` first on a Short). More than 15 hashtags makes YouTube ignore every hashtag on the video.

## Chapters
- YouTube needs the first chapter at `0:00`, at least three chapters, and each at least 10 s long.
- Start a chapter where its first scene starts, not where its title appears. For a silent render, add up the
  `seconds` column of `yamlreel script` (unless `music.snap` is on).
- A voiced render stretches scenes. Contact-sheet labels show times inside each scene, not scene starts: a final
  sheet's two stills sit at 35% and 92% of the scene, so scene length = (t2 - t1) / 0.57 and start = t1 - 0.35 x
  length. Or use the scene's first subtitle cue minus `voiceover.lead` (default 0.3 s). Round down to the second.

## Short from a longer video
- Write a separate spec (vertical, `subtitles`), not a crop of the landscape render: 6-8 scenes, one line each, under
  45 s including the voiced lead-in and tail (see `voiceover.md`).
- Keep the hook, the main beats (one per item in a list video) and the end question. Drop setup, how-it-works and
  anything that needs a full screenshot to read.
- Point viewers to the long video in the last line and the description.
