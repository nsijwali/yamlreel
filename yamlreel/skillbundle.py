"""The agent skill that ships inside yamlreel: where it is, and how to copy it where an agent looks for skills."""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

import yaml

SKILL_NAME = "yamlreel-video-skills"
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


class SkillError(RuntimeError):
    """The bundled skill is missing, or a target folder cannot be replaced safely."""


class ReplaceRefused(SkillError):
    """`--force` will not replace this folder (a git checkout, or something that is not this skill)."""


def skill_dir() -> Path:
    """The bundled skill folder. Reached through `__file__`: yamlreel is never imported from a zip."""
    folder = Path(__file__).resolve().parent / "skills" / SKILL_NAME
    if not (folder / "SKILL.md").is_file():
        raise SkillError(f"the bundled skill is missing ({folder}); reinstall yamlreel")
    return folder


def _skill_name(folder: Path) -> str | None:
    """`name` from the SKILL.md frontmatter of `folder`, or None when it has none."""
    try:
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        data = yaml.safe_load(m.group(1)) if m else None
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return None
    name = data.get("name") if isinstance(data, dict) else None
    return name if isinstance(name, str) else None


def _remove(path: Path) -> None:
    """Remove a link, file or folder. A symlink is unlinked, never followed."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _check_replaceable(target: Path) -> None:
    """With --force, only a symlink or a folder that is this skill may be replaced."""
    if target.is_symlink():
        return
    for folder in (target.resolve(), *target.resolve().parents):
        if (folder / ".git").exists():  # a folder, or the file a worktree or submodule has
            where = "a git checkout" if folder == target.resolve() else f"inside a git checkout ({folder})"
            raise ReplaceRefused(f"{target} is {where}; update it with git or remove it yourself")
    if not target.is_dir() or _skill_name(target) != SKILL_NAME:
        raise ReplaceRefused(f"{target} is not a {SKILL_NAME} folder; remove it yourself")


def install(dest: Path, force: bool) -> Path:
    """Copy the bundled skill to `<dest>/yamlreel-video-skills` and return that folder.

    `dest` is the parent (skills) folder, so the folder name always equals the skill's `name` and `force` can only touch
    that one folder. The copy goes to a temporary sibling and is moved into place; on any failure the temporary folder
    is removed and the old copy is restored.
    """
    src = skill_dir()
    dest = dest.expanduser()
    target = dest / SKILL_NAME
    exists = target.exists() or target.is_symlink()
    if exists:
        if not force:
            raise FileExistsError(f"{target} exists; pass --force to overwrite")
        _check_replaceable(target)
    dest.mkdir(parents=True, exist_ok=True)
    part = Path(tempfile.mkdtemp(prefix=f".{SKILL_NAME}.", suffix=".part", dir=dest))
    aside: Path | None = None
    try:
        staged = part / SKILL_NAME
        shutil.copytree(src, staged, ignore=_IGNORE)
        if exists:
            aside = part / "old"
            os.replace(target, aside)
        try:
            os.replace(staged, target)
        except OSError:
            if aside is not None:
                os.replace(aside, target)  # put the old copy back
                aside = None
            raise
        if aside is not None:
            _remove(aside)
            aside = None
    finally:
        shutil.rmtree(part, ignore_errors=True)
    return target
