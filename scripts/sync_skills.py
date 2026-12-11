"""Copy the skills listed in .claude/skills.toml from their upstream repos at the pinned ref.

Usage: uv run python scripts/sync_skills.py
Each listed skill folder replaces .claude/skills/<name>/ completely, so review with `git diff`.
To update a source, change its `ref` first. Who may invoke a skill is set in settings.json.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def checkout(repo: str, ref: str, into: Path) -> None:
    # Inside a git hook, GIT_DIR and GIT_INDEX_FILE point at the caller's repo: drop them.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for args in (
        ["init", "-q"],
        ["fetch", "-q", "--depth", "1", repo, ref],
        ["checkout", "-q", "FETCH_HEAD"],
    ):
        subprocess.run(["git", "-C", str(into), *args], check=True, env=env)


def copy_skill(src: Path, dest: Path, exclude: set[str]) -> None:
    def ignored(folder: str, names: list[str]) -> set[str]:
        rel = Path(folder).relative_to(src)
        return {n for n in names if (rel / n).as_posix() in exclude or n == "__pycache__"}

    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(src, dest, ignore=ignored)


def sync(manifest: Path, skills: Path) -> list[str]:
    sources = tomllib.loads(manifest.read_text(encoding="utf-8"))["source"]
    names = [Path(path).name for source in sources for path in source["skills"]]
    if duplicates := sorted({n for n in names if names.count(n) > 1}):
        raise SystemExit(f"duplicate skill folder names in {manifest}: {duplicates}")
    done = []
    for source in sources:
        with tempfile.TemporaryDirectory() as tmp:
            checkout(source["repo"], source["ref"], Path(tmp))
            if missing := [p for p in source["skills"] if not Path(tmp, p, "SKILL.md").is_file()]:
                raise SystemExit(f"no SKILL.md at {missing} in {source['repo']}@{source['ref']}")
            for path in source["skills"]:
                src = Path(tmp, path)
                copy_skill(src, skills / src.name, set(source.get("exclude", [])))
                done.append(f"{src.name} <- {source['repo']}@{source['ref'][:7]}")
    return done


if __name__ == "__main__":
    print("\n".join(sync(ROOT / ".claude" / "skills.toml", ROOT / ".claude" / "skills")))
    sys.exit(0)
