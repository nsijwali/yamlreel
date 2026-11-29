"""Command line interface: yamlreel render|validate|script|check-voice|init|story|config|skill|music|audit|polish."""
from __future__ import annotations

import argparse
import contextlib
import re
import shutil
import sys
from importlib import resources
from pathlib import Path

import yaml

from . import __version__
from . import music as music_mod
from . import polish as polish_mod
from . import profilereport
from . import story as story_mod
from . import subtitles as subs_mod
from . import voice as voice_mod
from . import voicecheck
from .config import CONFIG_FILENAME, config_base, Config, ConfigError, load_config, user_config_path
from .voice import VoiceError, VoiceServer
from .render import MAX_CONTACT_FRAMES, RenderError, Runtime, make_plan, only_label, render, share_copy
from . import proclife
from . import skillbundle
from .proclife import Deadlines
from .safety import UnsafeInput, resolve_local
from .signalexit import exit_on_signals
from .shots import CaptureError
from .specs import FORMATS, MUSIC_STYLES, SpecError, check_frame_budget, load_spec
from .theme import FontError, set_font_dirs
from .yamlpos import LocatedError


def _error_line(e: Exception) -> str:
    """`error: file:line: message` for a spec or outline error with a known line, else `error: message`."""
    line = e.line if isinstance(e, LocatedError) else None
    return f"error: {e.source}:{line}: {e}" if line else f"error: {e}"


def _templates() -> list[str]:
    root = resources.files("yamlreel") / "templates"
    return sorted(p.name[:-5] for p in root.iterdir() if p.name.endswith(".yaml") and not p.name.startswith("config"))


def _config(args: argparse.Namespace) -> Config:
    cfg = load_config(args.config, cli_allow_paths=args.allow_path, cli_allow_private_hosts=args.allow_private_hosts,
                      cli_voice_url=getattr(args, "voice_url", None))
    set_font_dirs(cfg.font_dirs)
    return cfg


def _runtime(spec: dict, cfg: Config, music_override: str | None = None, no_voice: bool = False) -> Runtime:
    roots = [Path(spec["_dir"]), *[p.parent for p in cfg.sources], *cfg.allow_paths]
    if music_override and music_override not in MUSIC_STYLES:
        roots.append(Path(music_override).expanduser().resolve().parent)  # named on the command line: trusted
    voice = VoiceServer(**cfg.voice_server) if cfg.voice_server and not no_voice else None
    return Runtime(roots=roots, allow_private_hosts=cfg.allow_private_hosts, chromium=cfg.chromium_path, voice=voice,
                   deadlines=Deadlines.from_config(cfg.timeouts))


def _confined_output_dir(spec: dict, cfg: Config) -> Path:
    """output_dir can come from a spec or project config, which may not be yours. Without --out it must
    stay under the spec's folder, the current folder, or a folder you passed to --allow-path."""
    out = Path(spec["output_dir"]).expanduser()
    out = (out if out.is_absolute() else Path.cwd() / out).resolve()
    for root in [Path(spec["_dir"]), Path.cwd(), *cfg.allow_paths]:
        try:
            out.relative_to(root.expanduser().resolve())
            return out
        except ValueError:
            continue
    raise SystemExit(f"error: output_dir {out} is outside the spec folder and the current folder. "
                     "Pass --out DIR to choose it explicitly.")


def cmd_validate(args: argparse.Namespace) -> int:
    cfg = _config(args)
    spec = load_spec(args.spec, cfg)
    total = sum(s["seconds"] for s in spec["scenes"])
    vo = spec.get("voiceover") or {}
    narrated = [sc for sc in spec["scenes"] if sc.get("narration_audio") or voice_mod.narration_text(sc, vo)]
    subtitled = sum(1 for sc in narrated if subs_mod.scene_settings(spec, sc) is not None
                    and (sc.get("narration_words") or voice_mod.narration_text(sc, vo)))
    print(f"ok: {len(spec['scenes'])} scenes, {total:.1f}s, theme={spec['theme']}, formats={spec['formats']}, "
          f"narrated={len(narrated)}, subtitled={subtitled}")
    return 0


SCRIPT_TITLE_FIELDS = ("title", "eyebrow", "question", "value", "text")   # the first one a scene has is its heading


def _script_rows(spec: dict) -> list[dict]:
    """One row per scene for the script sheet: every cell is plain text, '' when the scene has none."""
    vo = spec.get("voiceover") or {}
    rows = []
    for n, sc in enumerate(spec["scenes"]):
        heading = next((str(sc[k]) for k in SCRIPT_TITLE_FIELDS if sc.get(k) not in (None, "")), "")
        rows.append({"n": n, "type": sc["type"], "kicker": str(sc.get("kicker") or ""), "title": heading,
                     "caption": str(sc.get("caption") or ""), "narration": voice_mod.narration_text(sc, vo) or "",
                     "seconds": sc["seconds"]})
    return rows


def _md_cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def format_script(rows: list[dict], fmt: str) -> str:
    total = sum(r["seconds"] for r in rows)
    if fmt == "md":
        lines = ["| # | Type | Kicker | Title | Caption | Narration | Seconds |", "| --- | --- | --- | --- | --- | --- | --- |"]
        lines += [f"| {r['n']} | {r['type']} | {_md_cell(r['kicker'])} | {_md_cell(r['title'])} | {_md_cell(r['caption'])} "
                  f"| {_md_cell(r['narration'])} | {r['seconds']:.1f} |" for r in rows]
        return "\n".join(lines) + f"\n\nTotal: {total:.1f}s\n"
    blocks = []
    for r in rows:
        block = [f"Scene {r['n']} ({r['type']}, {r['seconds']:.1f}s)"]
        block += [f"  {label}: {r[key]}" for label, key in
                  (("Kicker", "kicker"), ("Title", "title"), ("Caption", "caption"), ("Narration", "narration"))]
        blocks.append("\n".join(block))
    return "\n\n".join(blocks) + f"\n\nTotal: {total:.1f}s\n"


def cmd_script(args: argparse.Namespace) -> int:
    """Print the script sheet for human review. Loads the spec exactly like `validate`; renders nothing."""
    cfg = _config(args)
    spec = load_spec(args.spec, cfg)
    if args.read_screen:
        spec["voiceover"] = {**spec["voiceover"], "read_screen": True}
    rows = _script_rows(spec)
    text = format_script(rows, args.format)
    dest = Path(args.out) if args.out else None
    if dest is not None and dest.exists() and not args.force:
        print(f"{dest} exists; pass --force to overwrite", file=sys.stderr)
        return 2
    narrated = [r for r in rows if r["narration"]]
    words = sum(len(r["narration"].split()) for r in narrated)
    if dest is None:
        sys.stdout.write(text)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        print(f"wrote {dest}")
    print(f"{len(rows)} scenes, {len(narrated)} narrated, ~{words} words", file=sys.stderr)
    return 0


_ONLY_ITEM = re.compile(r"([0-9]+)(?:-([0-9]+))?")  # ASCII digits only: \d would also accept other scripts' digits


def parse_only(text: str, n: int) -> list[int]:
    """`--only` text ('3', '2,4', '2-4', '1,3-5') as sorted unique scene numbers, for a video of `n` scenes."""
    span = f"scenes are numbered 0 to {n - 1}"
    picked: set[int] = set()
    for item in text.split(","):
        m = _ONLY_ITEM.fullmatch(item.strip())
        if m is None:
            raise SpecError(f"--only: '{item.strip()}' is not a scene number or range; use 3, 2,4 or 2-4 ({span})")
        lo, hi = int(m[1]), int(m[2] if m[2] is not None else m[1])
        if hi < lo:
            raise SpecError(f"--only: {lo}-{hi} is backwards; write {hi}-{lo}")
        if hi >= n:
            raise SpecError(f"--only: scene {hi} does not exist; {span}")
        picked.update(range(lo, hi + 1))
    return sorted(picked)


def _only_note(windows: list[tuple[int, int, float, float]], n_scenes: int, full: float) -> str:
    scenes = " + ".join(only_label([(a, b)]) for a, b, _, _ in windows)
    times = " + ".join(f"{s0:.2f}-{s1:.2f}s" for _, _, s0, s1 in windows)
    return (f"only: scenes {scenes} of 0-{n_scenes - 1}, {times} of the {full:.2f}s video "
            f"({sum(s1 - s0 for _, _, s0, s1 in windows):.2f}s)")


def _profile_text(fmt: str, p: dict, video_seconds: float) -> str:
    """The `--profile` report of one format: time per stage, then drawing time per scene type, slowest first."""
    total = p["total"] or 1e-9
    lines = [f"profile {fmt}: {p['total']:.1f}s for {video_seconds:.1f}s of video "
             f"({video_seconds / total:.1f}x real time, {p['frames']} frames)"]
    for name, sec in p["stages"]:
        lines.append(f"  {name:<26} {sec:7.2f}s  {100 * sec / total:3.0f}%")
    lines.append("  drawing by scene type (the poster and contact-sheet frames included):")
    for name, (sec, n) in sorted(p["scene_types"].items(), key=lambda kv: -kv[1][0]):
        lines.append(f"    {name:<24} {sec:7.2f}s  {n:5d} frames  {1000 * sec / max(n, 1):6.1f} ms/frame")
    return "\n".join(lines)


def cmd_render(args: argparse.Namespace) -> int:
    cfg = _config(args)
    spec = load_spec(args.spec, cfg)
    if args.no_voice and args.read_screen:
        raise ValueError("--no-voice and --read-screen cannot be used together")
    if args.no_voice:
        for sc in spec["scenes"]:
            sc.pop("narration", None)
            sc.pop("narration_audio", None)
        spec["voiceover"] = {**spec["voiceover"], "read_screen": False}
    elif args.read_screen:
        spec["voiceover"] = {**spec["voiceover"], "read_screen": True}
    formats = list(FORMATS) if args.format == "all" else [args.format] if args.format else spec["formats"]
    out_dir = Path(args.out) if args.out else _confined_output_dir(spec, cfg)
    scale = 0.5 if args.preview else 1.0
    if args.fps is not None and not 1 <= args.fps <= 60:
        raise SpecError("--fps must be an integer between 1 and 60")
    fps = 12 if args.preview else (args.fps or int(spec["fps"]))
    only = parse_only(args.only, len(spec["scenes"])) if args.only is not None else None
    chosen = spec["scenes"] if only is None else [spec["scenes"][i] for i in only]
    check_frame_budget(sum(s["seconds"] for s in chosen), fps, len(formats))
    if args.contact_frames is not None and not 1 <= args.contact_frames <= MAX_CONTACT_FRAMES:
        raise SpecError(f"--contact-frames must be an integer between 1 and {MAX_CONTACT_FRAMES}")
    rt = _runtime(spec, cfg, args.music, no_voice=args.no_voice)
    results = {}
    with contextlib.ExitStack() as stack:
        stack.enter_context(proclife.subprocess_deadline(rt.deadlines.subprocess))   # voice speed, mastering
        plan = None   # narration, timing and audio tracks: made once, shared by every format
        for fmt in formats:
            print(f"rendering {fmt} ...", flush=True)
            if plan is None:
                plan = stack.enter_context(make_plan(spec, fps, out_dir, rt, len(formats), only, args.music))
            results[fmt] = render(spec, fmt, out_dir, fps=fps, scale=scale, music_override=args.music, contact=True,
                                  runtime=rt, n_formats=len(formats), contact_frames=args.contact_frames, only=only,
                                  plan=plan)
    first = next(iter(results.values()))
    text, warns = share_copy(spec, first["full_seconds"], formats)
    if only is None:
        (out_dir / "share-copy.txt").write_text(text, encoding="utf-8")
    else:
        print(_only_note(first["windows"], len(spec["scenes"]), first["full_seconds"]), file=sys.stderr)
    for fmt, r in results.items():
        print(f"  {fmt}: {r['video']} ({r['seconds']:.1f}s, {r['size'][0]}x{r['size'][1]})")
        if r.get("mix"):
            m = r["mix"]
            print(f"  {fmt} mix: {m['lufs_before']:.1f} LUFS / {m['tp_before']:.1f} dBTP before mastering, "
                  f"{m['lufs']:.1f} LUFS / {m['tp']:.1f} dBTP after")
        warns += [f"{fmt}: {w}" for w in r["warnings"]]
    for w in warns:
        print(f"  warning: {w}", file=sys.stderr)
    if args.profile:
        for fmt, r in results.items():
            print(_profile_text(fmt, r["profile"], r["seconds"]))
            print("\n".join(profilereport.resource_lines(r["profile"], rt.deadlines)))
        print("\n".join(profilereport.version_lines(rt.chromium)))
    if only is None:
        print(f"share copy: {out_dir / 'share-copy.txt'}")
    return 0


def cmd_check_voice(args: argparse.Namespace) -> int:
    """Exit 0 clean (notes only), 1 for an ERROR or WARNING, 2 for a setup problem."""
    try:
        recognise = voicecheck.load_recogniser(args.model)   # first: nothing else matters without it
        cfg = _config(args)
        spec = load_spec(args.spec, cfg)
        if args.read_screen:
            spec["voiceover"] = {**spec["voiceover"], "read_screen": True}
        cache = (Path(args.out) if args.out else _confined_output_dir(spec, cfg)) / ".cache"
        rt = _runtime(spec, cfg)
        findings = voicecheck.check_spec(spec, rt.voice, cache,
                                         lambda p: resolve_local(p, Path(spec.get("_dir", ".")), rt.roots), recognise)
    except (SpecError, ConfigError, UnsafeInput, VoiceError) as e:
        print(_error_line(e), file=sys.stderr)
        return 2
    except SystemExit as e:  # _confined_output_dir
        print(e.code, file=sys.stderr)
        return 2
    for f in findings:
        print(f.line())
    errors = sum(f.level == "ERROR" for f in findings)
    warnings = sum(f.level == "WARNING" for f in findings)
    print(f"checked {findings.checked} of {findings.narrated} narrated scenes: "
          f"{errors} error{'s' * (errors != 1)}, {warnings} warning{'s' * (warnings != 1)}")
    return 1 if errors or warnings else 0


def _copy_template(name: str, dest: Path, force: bool) -> int:
    if dest.exists() and not force:
        print(f"{dest} exists; pass --force to overwrite", file=sys.stderr)
        return 2
    dest.parent.mkdir(parents=True, exist_ok=True)
    with resources.as_file(resources.files("yamlreel") / "templates" / f"{name}.yaml") as src:
        shutil.copyfile(src, dest)
    print(f"wrote {dest}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    names = _templates()
    if args.template not in names:
        print(f"unknown template {args.template!r}; choose from {', '.join(names)}", file=sys.stderr)
        return 2
    return _copy_template(args.template, Path(args.dest), args.force)


def cmd_story(args: argparse.Namespace) -> int:
    src = Path(args.outline)
    dest = Path(args.out) if args.out else src.with_name(f"{src.stem}.spec.yaml")
    if dest.exists() and not args.force:
        print(f"{dest} exists; pass --force to overwrite", file=sys.stderr)
        return 2
    outline = story_mod.load_outline(src)
    text = story_mod.generate(outline, src.name, theme=args.theme, fmt=args.format, lineart=not args.no_lineart)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    print(f"wrote {dest} ({len(outline['steps'])} steps); fill in the TODO placeholders, then: "
          f"yamlreel render {dest} --preview --no-voice")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    if args.action == "init":
        dest = user_config_path() if args.user else Path(CONFIG_FILENAME)
        return _copy_template("config.example", dest, args.force)
    cfg = _config(args)
    shown = dict(cfg.data)
    shown["_sources"] = [str(p) for p in cfg.sources] or ["(none: built-in defaults)"]
    shown["_allow_paths"] = [str(p) for p in cfg.allow_paths]
    shown["_allow_private_hosts"] = cfg.allow_private_hosts
    print(yaml.safe_dump(shown, sort_keys=False, allow_unicode=True))
    return 0


def cmd_skill(args: argparse.Namespace) -> int:
    try:
        if args.action == "path":
            print(skillbundle.skill_dir())
            return 0
        target = skillbundle.install(Path(args.dest), args.force)
    except FileExistsError as e:
        print(e, file=sys.stderr)
        return 2
    except skillbundle.ReplaceRefused as e:
        print(e, file=sys.stderr)
        return 2
    except (skillbundle.SkillError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"installed {target}")
    print("start a new agent session to load it")
    return 0


def cmd_music(args: argparse.Namespace) -> int:
    music = music_mod
    defaults = music.STYLE_DEFAULTS[args.style]
    bpm = args.bpm if args.bpm is not None else defaults["bpm"]
    root = args.root or defaults["root"]
    scale = args.scale or defaults["scale"]
    try:
        wav = music.write_wav_stream(Path(args.out), music.blocks(args.style, args.seconds, bpm, root, scale, args.seed))
    except ValueError as e:
        raise SystemExit(f"error: {e}")
    print(f"wrote {wav}")
    return 0


def _subprocess_deadline() -> contextlib.AbstractContextManager[None]:
    """`timeouts.subprocess` from the configs, for commands that do not otherwise read them (audit, polish)."""
    return proclife.subprocess_deadline(Deadlines.from_config(load_config().timeouts).subprocess)


def cmd_audit(args: argparse.Namespace) -> int:
    with _subprocess_deadline():
        rep = polish_mod.audit_video(Path(args.video).expanduser(), args.target_lufs)
    print("\n".join(rep.lines))
    return 1 if args.strict and rep.warnings else 0


def cmd_polish(args: argparse.Namespace) -> int:
    video = Path(args.video).expanduser()
    out = Path(args.out).expanduser() if args.out else video.with_name(f"{video.stem}-polished.mp4")
    with _subprocess_deadline():
        done = polish_mod.polish_video(video, out, Path(args.sfx).expanduser() if args.sfx else None, args.loudness,
                                       [Path(a) for a in args.allow_path], args.force)
    print(f"wrote {done}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="yamlreel", description="Render short videos from a YAML spec.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="project config file (default: ./yamlreel.config.yaml)")
    common.add_argument("--allow-path", action="append", default=[], metavar="DIR",
                        help="also let the spec read images, pages and music from DIR (repeatable)")
    common.add_argument("--allow-private-hosts", action="store_true",
                        help="let `shot` capture localhost and private-network URLs")
    common.add_argument("--voice-url", metavar="URL",
                        help="text-to-speech server for scene narration, e.g. VoiceStudio at http://127.0.0.1:3900/mcp/")
    common.add_argument("--read-screen", action="store_true",
                        help="voiceover reads the text shown on screen for every scene without its own narration")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", parents=[common], help="check a spec without rendering")
    v.add_argument("spec")
    v.set_defaults(fn=cmd_validate)
    sc = sub.add_parser("script", parents=[common], help="print every scene's kicker, title, caption and narration for review")
    sc.add_argument("spec")
    sc.add_argument("--format", choices=["md", "text"], default="md", help="md: one table row per scene (default); text: a block per scene")
    sc.add_argument("--out", help="write the sheet to FILE instead of stdout")
    sc.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    sc.set_defaults(fn=cmd_script)
    r = sub.add_parser("render", parents=[common], help="render video, poster, contact sheet and share copy")
    r.add_argument("spec")
    r.add_argument("--out", help="output folder (default: output_dir from config)")
    r.add_argument("--format", choices=[*FORMATS, "all"], help="override the spec's formats")
    r.add_argument("--music", help="a music style (koto, ambient, lofi, pulse, piano), none, or a path to an audio file (overrides the spec)")
    r.add_argument("--fps", type=int, help="frames per second, 1-60 (default: fps from config)")
    r.add_argument("--no-voice", action="store_true",
                   help="skip all narration (music only); no text-to-speech server needed")
    r.add_argument("--only", metavar="N,A-B",
                   help="render only these scenes (0-based, e.g. 3, 2,4 or 2-4), cut out of the full video; "
                        "writes video-scenes-<N>.mp4 beside the full outputs")
    r.add_argument("--preview", action="store_true", help="half size, 12 fps: fast look at timing and layout")
    r.add_argument("--profile", action="store_true", help="print where the render time went: per stage and per scene type")
    r.add_argument("--contact-frames", type=int, metavar="N",
                   help="stills per scene on the contact sheet, 1-8 (default: 2); one row per scene")
    r.set_defaults(fn=cmd_render)
    cv = sub.add_parser("check-voice", parents=[common],
                        help="transcribe the cached narration clips and compare them with the narration text")
    cv.add_argument("spec")
    cv.add_argument("--out", help="the output folder used by render; its .cache holds the clips (default: output_dir from config)")
    cv.add_argument("--model", default=voicecheck.DEFAULT_MODEL,
                    help=f"faster-whisper model name or a local model path (default: {voicecheck.DEFAULT_MODEL})")
    cv.set_defaults(fn=cmd_check_voice)
    i = sub.add_parser("init", help="write a starter spec")
    i.add_argument("template", help=f"one of: {', '.join(_templates())}")
    i.add_argument("dest")
    i.add_argument("--force", action="store_true")
    i.set_defaults(fn=cmd_init)
    st = sub.add_parser("story", help="turn an outline (hook, problem, steps, question) into a starter spec")
    st.add_argument("outline", help="the outline YAML")
    st.add_argument("--out", help="where to write the spec (default: <outline>.spec.yaml next to the outline)")
    st.add_argument("--theme", help="theme name to put in the spec")
    st.add_argument("--format", choices=list(FORMATS), help="the one format to put in the spec")
    st.add_argument("--no-lineart", action="store_true",
                    help="open with the typed-line hook instead of the line-art presenter (which needs Chromium)")
    st.add_argument("--force", action="store_true", help="overwrite an existing file")
    st.set_defaults(fn=cmd_story)
    c = sub.add_parser("config", parents=[common], help="show the effective config, or write a starter config file")
    c.add_argument("action", choices=["show", "init"])
    c.add_argument("--user", action="store_true", help="with init: write the user config (~/.config/yamlreel/config.yaml)")
    c.add_argument("--force", action="store_true")
    c.set_defaults(fn=cmd_config)
    sk = sub.add_parser("skill", help="the bundled agent skill: print its folder, or copy it where your agent looks")
    sk.add_argument("action", choices=["path", "install"])
    sk.add_argument("--dest", default="~/.claude/skills", help="with install: the skills folder to install into")
    sk.add_argument("--force", action="store_true", help="with install: replace an existing copy")
    sk.set_defaults(fn=cmd_skill)
    m = sub.add_parser("music", help="generate a music track on its own")
    m.add_argument("--style", choices=sorted(music_mod.STYLE_DEFAULTS), default="koto")
    m.add_argument("--seconds", type=float, default=20)
    m.add_argument("--bpm", type=float, help="default: the style's own")
    m.add_argument("--root", help="default: the style's own")
    m.add_argument("--scale", help="default: the style's own")
    m.add_argument("--seed", type=int, default=7)
    m.add_argument("--out", default="music.wav")
    m.set_defaults(fn=cmd_music)
    a = sub.add_parser("audit", help="check a finished video: loudness, true peak, loop, short-form format")
    a.add_argument("video")
    a.add_argument("--target-lufs", type=float, default=polish_mod.TARGET_LUFS, help="loudness to compare with (default: -14)")
    a.add_argument("--strict", action="store_true", help="exit 1 when anything warns (for scripts and CI)")
    a.set_defaults(fn=cmd_audit)
    pl = sub.add_parser("polish", help="mix sound effects into a finished video and/or normalise its loudness")
    pl.add_argument("video")
    pl.add_argument("--sfx", metavar="EVENTS.yaml", help="timed sound effects: a `sfx:` list of {at, kind|file, gain}")
    pl.add_argument("--loudness", type=float, metavar="LUFS", help="normalise to this integrated loudness, e.g. -14")
    pl.add_argument("--out", help="output file (default: <video>-polished.mp4)")
    pl.add_argument("--allow-path", action="append", default=[], metavar="DIR",
                    help="also let the events file use recordings from DIR (repeatable)")
    pl.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    pl.set_defaults(fn=cmd_polish)
    args = p.parse_args(argv)
    try:
        with exit_on_signals():   # SIGTERM/SIGHUP unwind like Ctrl-C, so the encoder and temporary folders are cleaned up
            return args.fn(args)
    except (SpecError, ConfigError, RenderError, CaptureError, UnsafeInput, FontError, VoiceError, ValueError) as e:
        print(_error_line(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
