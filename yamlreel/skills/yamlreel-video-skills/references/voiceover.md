# Voiceover (optional, bring your own)

The skill renders music-only video by default. Voice is opt-in, and only with a **local** text-to-speech server the
user names.

- yamlreel speaks MCP "Streamable HTTP" and calls the server's `generate_speech` tool, which must return audio
  inline. Any server that does so works.
- Narration text is sent to that server. Keep it on `127.0.0.1`, `localhost` or `::1`: `render.py` refuses any other
  host for `--voice-url`.
- Run: `python3 scripts/render.py videos/<slug>/spec.yaml --voice-url http://127.0.0.1:<port>/mcp/`.
- Each scene's `narration:` is spoken; `narration: false` keeps it silent. Scene length grows to fit the speech.
- To choose a voice or language, the user sets `voiceover: {voice, language}` in their spec or user config. This
  skill ships no voice, voice profile or recording.
- Optional word-by-word captions: add `subtitles: true` to the spec (visible only in voiced renders).
- A voiced video runs longer than its narration alone: each scene adds a lead-in and a tail (with captions, budget
  about 1 s per scene). Plan a length cap (a Short under 60 s) from words plus that budget, and check the real length
  after the first voiced preview. To shorten, cut narration words or drop a scene; do not speed up the voice.
- Narration audio is cached per render folder (`<out>/preview/.cache`, `<out>/final/.cache`). Re-running the same
  stage after visual-only fixes reuses it; the first final render calls the server again. Deleting the folder loses it.
- Do not edit `~/.config/yamlreel/config.yaml` without the user's yes.
- Check the licence of the TTS model before monetising a voiced video.
