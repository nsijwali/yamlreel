"""`yamlreel skill path|install`: where the bundled agent skill is, and copying it where an agent looks."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from yamlreel import skillbundle
from yamlreel.cli import main
from yamlreel.skillbundle import SKILL_NAME, skill_dir


def files_of(folder: Path) -> set[str]:
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def snapshot(folder: Path) -> dict[str, bytes]:
    return {rel: (folder / rel).read_bytes() for rel in files_of(folder)}


def test_skill_path(capsys):
    assert main(["skill", "path"]) == 0
    printed = Path(capsys.readouterr().out.strip())
    assert printed == skill_dir()
    assert (printed / "SKILL.md").is_file()


def test_skill_path_reports_a_broken_install(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(skillbundle, "__file__", str(tmp_path / "skillbundle.py"))
    assert main(["skill", "path"]) == 1
    assert capsys.readouterr().err.startswith("error: the bundled skill is missing (")


def test_install_into_named_folder(tmp_path, capsys):
    assert main(["skill", "install", "--dest", str(tmp_path / "skills")]) == 0
    target = tmp_path / "skills" / SKILL_NAME
    assert files_of(target) == files_of(skill_dir())
    out = capsys.readouterr().out.splitlines()
    assert out == [f"installed {target}", "start a new agent session to load it"]


def test_install_default_dest(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["skill", "install"]) == 0
    assert (tmp_path / ".claude" / "skills" / SKILL_NAME / "SKILL.md").is_file()


def test_install_refuses_existing_without_force(tmp_path, capsys):
    dest = tmp_path / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    (dest / SKILL_NAME / "SKILL.md").write_text("edited\n", encoding="utf-8")
    before = snapshot(dest / SKILL_NAME)
    capsys.readouterr()
    assert main(["skill", "install", "--dest", str(dest)]) == 2
    assert capsys.readouterr().err.strip() == f"{dest / SKILL_NAME} exists; pass --force to overwrite"
    assert snapshot(dest / SKILL_NAME) == before


def test_force_replaces_own_copy(tmp_path):
    dest = tmp_path / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    (dest / SKILL_NAME / "stale.txt").write_text("old\n", encoding="utf-8")
    (dest / SKILL_NAME / "SKILL.md").write_text(skill_dir().joinpath("SKILL.md").read_text(encoding="utf-8"),
                                                  encoding="utf-8")
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 0
    assert not (dest / SKILL_NAME / "stale.txt").exists()
    assert files_of(dest / SKILL_NAME) == files_of(skill_dir())
    assert [p.name for p in dest.iterdir()] == [SKILL_NAME], "no temporary folder is left"


def test_force_refuses_git_checkout_and_foreign_folder(tmp_path, capsys):
    git_dest, foreign_dest = tmp_path / "git", tmp_path / "foreign"
    checkout = git_dest / SKILL_NAME
    (checkout / ".git").mkdir(parents=True)
    shutil.copy(skill_dir() / "SKILL.md", checkout / "SKILL.md")
    foreign = foreign_dest / SKILL_NAME
    foreign.mkdir(parents=True)
    (foreign / "SKILL.md").write_text("---\nname: something-else\n---\nhi\n", encoding="utf-8")
    (foreign / "notes.txt").write_text("mine\n", encoding="utf-8")
    keep_git, keep_foreign = snapshot(checkout), snapshot(foreign)

    assert main(["skill", "install", "--dest", str(git_dest), "--force"]) == 2
    assert capsys.readouterr().err.strip() == f"{checkout} is a git checkout; update it with git or remove it yourself"
    assert main(["skill", "install", "--dest", str(foreign_dest), "--force"]) == 2
    assert capsys.readouterr().err.strip() == f"{foreign} is not a {SKILL_NAME} folder; remove it yourself"
    assert snapshot(checkout) == keep_git and (checkout / ".git").is_dir()
    assert snapshot(foreign) == keep_foreign


def test_force_replaces_symlink_not_its_target(tmp_path):
    dest = tmp_path / "skills"
    dest.mkdir()
    precious = tmp_path / "precious"
    precious.mkdir()
    (precious / "keep.txt").write_text("keep\n", encoding="utf-8")
    (dest / SKILL_NAME).symlink_to(precious, target_is_directory=True)
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 0
    target = dest / SKILL_NAME
    assert target.is_dir() and not target.is_symlink()
    assert (precious / "keep.txt").read_text(encoding="utf-8") == "keep\n"
    assert files_of(precious) == {"keep.txt"}


def test_failed_copy_leaves_old_copy_and_no_part_dirs(tmp_path, monkeypatch, capsys):
    dest = tmp_path / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    old = snapshot(dest / SKILL_NAME)

    def boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(skillbundle.shutil, "copytree", boom)
    capsys.readouterr()
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 1
    assert capsys.readouterr().err.strip() == "error: disk full"
    assert snapshot(dest / SKILL_NAME) == old
    assert [p.name for p in dest.iterdir()] == [SKILL_NAME], "no *.part folder remains"


def test_failed_move_restores_the_old_copy(tmp_path, monkeypatch):
    dest = tmp_path / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    old = snapshot(dest / SKILL_NAME)
    real_replace = skillbundle.os.replace
    calls: list[str] = []

    def flaky(src, dst):
        calls.append(Path(dst).name)
        if len(calls) == 2:  # the second move: the new copy into place
            raise OSError("cannot move")
        return real_replace(src, dst)

    monkeypatch.setattr(skillbundle.os, "replace", flaky)
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 1
    monkeypatch.undo()
    assert snapshot(dest / SKILL_NAME) == old
    assert [p.name for p in dest.iterdir()] == [SKILL_NAME]


def test_path_ignores_dest_and_force(capsys):
    assert main(["skill", "path", "--dest", "/nonexistent/x", "--force"]) == 0
    assert Path(capsys.readouterr().out.strip()) == skill_dir()


def test_install_skips_caches(tmp_path, monkeypatch):
    src = tmp_path / "pkg" / "skills" / SKILL_NAME
    (src / "scripts" / "__pycache__").mkdir(parents=True)
    (src / "SKILL.md").write_text("---\nname: yamlreel-video-skills\n---\n", encoding="utf-8")
    (src / "scripts" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (src / "scripts" / "__pycache__" / "a.cpython-312.pyc").write_bytes(b"\0")
    monkeypatch.setattr(skillbundle, "__file__", str(tmp_path / "pkg" / "skillbundle.py"))
    target = skillbundle.install(tmp_path / "out", False)
    assert files_of(target) == {"SKILL.md", "scripts/a.py"}
    assert not (target / "scripts" / "__pycache__").exists()


def test_force_refuses_a_skill_folder_inside_a_git_checkout(tmp_path, capsys):
    import subprocess
    repo = tmp_path / "repo"
    dest = repo / ".claude" / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    target = dest / SKILL_NAME
    (target / "SKILL.md").write_text(skill_dir().joinpath("SKILL.md").read_text(encoding="utf-8") + "\nmy edit\n",
                                     encoding="utf-8")
    (target / "notes.txt").write_text("untracked\n", encoding="utf-8")
    before = snapshot(target)
    capsys.readouterr()
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 2
    err = capsys.readouterr().err.strip()
    assert err == f"{target} is inside a git checkout ({repo.resolve()}); update it with git or remove it yourself"
    assert snapshot(target) == before


def test_force_refuses_when_git_is_a_file(tmp_path):
    repo = tmp_path / "wt"
    dest = repo / "skills"
    assert main(["skill", "install", "--dest", str(dest)]) == 0
    (repo / ".git").write_text("gitdir: /elsewhere\n", encoding="utf-8")  # a worktree or submodule
    before = snapshot(dest / SKILL_NAME)
    assert main(["skill", "install", "--dest", str(dest), "--force"]) == 2
    assert snapshot(dest / SKILL_NAME) == before
