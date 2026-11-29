#!/usr/bin/env python3
"""Fail unless the wheel ships exactly the tracked files under yamlreel/skills/ (so no .pyc and nothing missing).

Usage: python ci/check_wheel_skill.py [--untracked] dist/yamlreel-*.whl
--untracked also counts files git does not track yet (but still honours .gitignore): for a check before the first commit.
Run from the repository root. Stdlib only.
"""
from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

PREFIX = "yamlreel/skills/"


def wheel_entries(wheel: Path) -> set[str]:
    with zipfile.ZipFile(wheel) as zf:
        return {n for n in zf.namelist() if n.startswith(PREFIX) and not n.endswith("/")}


def tracked_files(untracked: bool = False) -> set[str]:
    cmd = ["git", "ls-files", *(["--cached", "--others", "--exclude-standard"] if untracked else []), PREFIX]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return {line for line in out.splitlines() if line}


def main(argv: list[str]) -> int:
    untracked = "--untracked" in argv
    args = [a for a in argv if a != "--untracked"]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    wheel = Path(args[0])
    in_wheel, in_git = wheel_entries(wheel), tracked_files(untracked)
    if not in_git:
        print(f"no tracked files under {PREFIX}; run from the repository root", file=sys.stderr)
        return 1
    missing, extra = sorted(in_git - in_wheel), sorted(in_wheel - in_git)
    for name in missing:
        print(f"missing from the wheel: {name}", file=sys.stderr)
    for name in extra:
        print(f"in the wheel but not tracked: {name}", file=sys.stderr)
    if missing or extra:
        return 1
    print(f"ok: {len(in_wheel)} skill files in {wheel.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
