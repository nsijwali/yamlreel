"""The agent skill that ships inside yamlreel stays in step with the tool: registries, snippets, packaging, hygiene."""
from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from yamlreel import __version__
from yamlreel.scenes import SCENE_TYPES
from yamlreel.skillbundle import SKILL_NAME, skill_dir
from yamlreel.specs import MUSIC_STYLES, validate
from yamlreel.theme import THEMES

ROOT = Path(__file__).resolve().parent.parent
SKILL = skill_dir()
SKILL_MD = SKILL / "SKILL.md"
REFS = sorted((SKILL / "references").glob("*.md"))
FENCE = re.compile(r"```yaml\n(.*?)```", re.S)
MAX_SKILL_LINES = 150


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("YAMLREEL_CONFIG", str(tmp_path / "no-config.yaml"))
    monkeypatch.chdir(tmp_path)


def frontmatter() -> dict[str, Any]:
    m = re.match(r"---\n(.*?)\n---\n", SKILL_MD.read_text(encoding="utf-8"), re.S)
    assert m, "SKILL.md has no frontmatter"
    data = yaml.safe_load(m.group(1))
    assert isinstance(data, dict)
    return data


def skill_files() -> list[Path]:
    return sorted(p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")


def scene_sections() -> dict[str, str]:
    text = (SKILL / "references" / "scene-types.md").read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def test_frontmatter_name_equals_folder():
    fm = frontmatter()
    assert fm["name"] == SKILL_NAME == SKILL.name
    assert re.fullmatch(r"[a-z0-9-]{1,64}", fm["name"])
    assert len(fm["description"]) <= 1024
    assert fm["license"] == "MIT"
    assert len(SKILL_MD.read_text(encoding="utf-8").splitlines()) <= MAX_SKILL_LINES


def test_skill_md_paths_exist():
    text = SKILL_MD.read_text(encoding="utf-8")
    paths = set(re.findall(r"\b((?:references|scripts|examples)/[\w./-]*\w)", text))
    assert paths, "SKILL.md names no bundled files"
    for rel in sorted(paths):
        if "*" in rel:
            assert list(SKILL.glob(rel)), rel
        else:
            assert (SKILL / rel).exists(), f"SKILL.md names {rel}, which does not exist"
    for ref in REFS:  # every reference is reachable from SKILL.md
        assert f"references/{ref.name}" in text, f"SKILL.md does not mention references/{ref.name}"


def test_scene_type_headings_equal_registry():
    text = (SKILL / "references" / "scene-types.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^## (\w+)$", text, re.M)) == set(SCENE_TYPES)


def one_line(pattern: str, path: Path) -> list[str]:
    hits = re.findall(pattern, path.read_text(encoding="utf-8"), re.M)
    assert len(hits) == 1, f"{path.name}: expected exactly one line matching {pattern!r}, found {len(hits)}"
    return hits[0].split(", ")


def test_themes_and_music_lines_equal_registry():
    for path in (SKILL_MD, SKILL / "references" / "scene-types.md"):
        assert set(one_line(r"^Themes: (.+)$", path)) == set(THEMES), path.name
    assert set(one_line(r"^Music styles: (.+)$", SKILL / "references" / "scene-types.md")) == set(MUSIC_STYLES)


def test_each_scene_section_has_a_matching_snippet():
    sections = {name: body for name, body in scene_sections().items() if re.fullmatch(r"\w+", name)}
    assert set(sections) == set(SCENE_TYPES)
    for name, body in sections.items():
        blocks = FENCE.findall(body)
        assert blocks, f"## {name} has no yaml block"
        kinds = {scene.get("type") for b in blocks for scene in yaml.safe_load(b) if isinstance(scene, dict)}
        assert name in kinds, f"## {name} has no snippet of type {name}"


def as_spec(block: str) -> dict[str, Any] | None:
    data = yaml.safe_load(block)
    if isinstance(data, list):  # a scene list
        spec: dict[str, Any] = {"theme": "midnight", "formats": ["square"], "mix": {}, "scenes": data}
        return spec
    if isinstance(data, dict) and "scenes" in data:  # a whole spec
        spec = {"theme": "midnight", "formats": ["square"], **data}
        if "mix" not in spec and "sfx" in block:
            spec["mix"] = {}
        return spec
    return None  # polish's events file: its `kind:` vocabulary belongs to test_polish.py


def snippets() -> list[tuple[str, str]]:
    return [(f"{p.name}#{i}", m) for p in REFS for i, m in enumerate(FENCE.findall(p.read_text(encoding="utf-8")))]


@pytest.mark.parametrize("name,block", snippets(), ids=[n for n, _ in snippets()])
def test_reference_snippets_validate(name, block):
    spec = as_spec(block)
    if spec is None:
        assert name.startswith("polish.md"), f"{name} is neither a scene list nor a spec"
        return
    assert validate(spec)["scenes"], name


def test_there_are_snippets_to_validate():
    assert len(snippets()) >= 20


@pytest.mark.parametrize("example", sorted((SKILL / "examples").glob("*.yaml")), ids=lambda p: p.stem)
def test_examples_validate_and_are_clean(example):
    text = example.read_text(encoding="utf-8")
    spec = validate(yaml.safe_load(text))
    assert spec["meta"]["title"]
    assert isinstance(spec["music"]["seed"], int), "fix music.seed so renders repeat"
    assert not re.search(r"^\s*watermark:", text, re.M)
    assert not re.search(r"\bTODO\b", re.sub(r"(^|\s)#.*$", "", text, flags=re.M))
    assert all(s["type"] not in ("lineart", "shot") for s in spec["scenes"])


def test_bundle_hygiene():
    banned = ("/Users/", "/home/", "profile id", "VoiceStudio", ":3900")
    for path in skill_files():
        assert path.suffix not in (".wav", ".mp3", ".png"), path
        text = path.read_text(encoding="utf-8")
        for needle in banned:
            assert needle.lower() not in text.lower(), f"{path.relative_to(SKILL)} contains {needle!r}"


def package_data_patterns() -> list[str]:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r"\[tool\.setuptools\.package-data\]\s*yamlreel\s*=\s*\[(.*?)\]", text, re.S)
    assert m, "no package-data list for yamlreel"
    return re.findall(r'"([^"]+)"', m.group(1))


def test_package_data_covers_the_skill():
    pkg = ROOT / "yamlreel"
    matched: set[Path] = set()
    for pattern in package_data_patterns():
        matched.update(p for p in pkg.glob(pattern) if p.is_file())
    shipped = {p for p in matched if (pkg / "skills") in p.parents}
    assert shipped == set(skill_files())
    assert not any(p.suffix == ".pyc" or "__pycache__" in p.parts for p in matched)
    assert not any(fnmatch.fnmatch(pat, "*[*][*]*") for pat in package_data_patterns()), "no recursive globs"


def test_check_setup_floor_within_version():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SKILL / "scripts"))
    try:
        import check_setup
    finally:
        sys.path.remove(str(SKILL / "scripts"))
    here = tuple(int(x) for x in re.findall(r"\d+", __version__)[:3])
    assert check_setup.MIN_VERSION <= here
    assert "yamlreel>=" + ".".join(map(str, check_setup.MIN_VERSION)) in frontmatter()["compatibility"]


def test_sources_credit():
    text = (SKILL / "references" / "sources.md").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 win4r" in text
    assert "Permission is hereby granted, free of charge" in text
    assert "github.com/win4r/video-director" in text


def test_marketplace_lists_the_one_bundled_skill():
    import json
    data = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert data["name"] == "yamlreel"
    (plugin,) = data["plugins"]
    assert plugin["name"] == SKILL_NAME and plugin["source"] == "./" and plugin["strict"] is False
    assert plugin["skills"] == ["./" + SKILL.relative_to(ROOT).as_posix()]
    assert not (ROOT / ".claude-plugin" / "plugin.json").exists()
    assert not (ROOT / "skills").exists(), "the repo has one copy of the skill, under yamlreel/skills"
