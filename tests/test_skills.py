"""Skills: the vendoring script, the manifest, and the context every session pays for."""

import importlib.util
import json
import os
import subprocess
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
CLAUDE = ROOT / ".claude"
LISTING_BUDGET = 1600  # characters of skill name + description Claude sees in every session


def load_sync() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "sync_skills", ROOT / "scripts" / "sync_skills.py"
    )
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(repo: Path, *args: str) -> str:
    # Under `git commit`, the hook environment (GIT_DIR, GIT_INDEX_FILE) points at this repo.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    config = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    done = subprocess.run(
        ["git", *config, *args], cwd=repo, env=env, check=True, capture_output=True
    )
    return done.stdout.decode().strip()


@pytest.fixture
def upstream(tmp_path: Path) -> tuple[str, str]:
    repo = tmp_path / "upstream"
    for rel in [
        "skills/foo/SKILL.md",
        "skills/foo/agents/x.yaml",
        "skills/foo/a/b.py",
        "bar/SKILL.md",
    ]:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(rel)
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "init")
    git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")
    return repo.as_uri(), git(repo, "rev-parse", "HEAD")


def test_sync_replaces_listed_skills_without_excluded_paths(
    tmp_path: Path, upstream: tuple[str, str]
) -> None:
    url, sha = upstream
    skills = tmp_path / "skills"
    (skills / "foo").mkdir(parents=True)
    (skills / "foo" / "stale.md").write_text("removed upstream")
    manifest = tmp_path / "skills.toml"
    manifest.write_text(
        f'[[source]]\nrepo = "{url}"\nref = "{sha}"\n'
        'skills = ["skills/foo"]\nexclude = ["agents", "a/b.py"]\n'
    )
    assert load_sync().sync(manifest, skills) == [f"foo <- {url}@{sha[:7]}"]
    files = sorted(p.relative_to(skills).as_posix() for p in skills.rglob("*") if p.is_file())
    assert files == ["foo/SKILL.md"]


def manifest_for(tmp_path: Path, upstream: tuple[str, str], *paths: str) -> Path:
    url, sha = upstream
    manifest = tmp_path / "skills.toml"
    manifest.write_text(f'[[source]]\nrepo = "{url}"\nref = "{sha}"\nskills = {list(paths)!r}\n')
    return manifest


def test_sync_ignores_the_git_hook_environment(
    tmp_path: Path, upstream: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "callers-repo"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "callers-index"))
    load_sync().sync(manifest_for(tmp_path, upstream, "skills/foo"), tmp_path / "skills")
    assert (tmp_path / "skills" / "foo" / "SKILL.md").is_file()
    assert not (tmp_path / "callers-repo").exists()
    assert not (tmp_path / "callers-index").exists()


def test_sync_keeps_local_copy_when_upstream_path_is_missing(
    tmp_path: Path, upstream: tuple[str, str]
) -> None:
    local = tmp_path / "skills" / "gone" / "SKILL.md"
    local.parent.mkdir(parents=True)
    local.write_text("local copy")
    with pytest.raises(SystemExit, match=r"no SKILL\.md"):
        load_sync().sync(manifest_for(tmp_path, upstream, "skills/gone"), tmp_path / "skills")
    assert local.read_text() == "local copy"


def test_sync_rejects_two_skills_with_one_folder_name(
    tmp_path: Path, upstream: tuple[str, str]
) -> None:
    manifest = manifest_for(tmp_path, upstream, "skills/foo", "other/foo")
    with pytest.raises(SystemExit, match="duplicate"):
        load_sync().sync(manifest, tmp_path / "skills")


def frontmatter(path: Path) -> dict[str, Any]:
    head = path.read_text(encoding="utf-8").split("---", 2)
    return yaml.safe_load(head[1]) if len(head) == 3 and not head[0].strip() else {}


def skill_files() -> list[Path]:
    return sorted((CLAUDE / "skills").glob("*/SKILL.md"))


def listed_chars(skill: dict[str, Any], state: str) -> int:
    """Characters a skill adds to the listing that loads into every session."""
    if skill.get("disable-model-invocation") or state in ("user-invocable-only", "off"):
        return 0
    text = "" if state == "name-only" else skill["description"] + skill.get("when_to_use", "")
    return len(skill["name"]) + len(text)


@pytest.mark.parametrize(
    ("skill", "state", "chars"),
    [
        ({"name": "ab", "description": "xyz"}, "on", 5),
        ({"name": "ab", "description": "xyz", "when_to_use": "w"}, "on", 6),
        ({"name": "ab", "description": "xyz"}, "name-only", 2),
        ({"name": "ab", "description": "xyz"}, "user-invocable-only", 0),
        ({"name": "ab", "description": "xyz", "disable-model-invocation": True}, "on", 0),
    ],
)
def test_listed_chars(skill: dict[str, Any], state: str, chars: int) -> None:
    assert listed_chars(skill, state) == chars


def test_skill_listing_within_budget() -> None:
    overrides = json.loads((CLAUDE / "settings.json").read_text())["skillOverrides"]
    skills = [frontmatter(path) for path in skill_files()]
    used = sum(listed_chars(s, overrides.get(s["name"], "on")) for s in skills)
    assert used <= LISTING_BUDGET, (
        f"skills add {used} characters to every session (budget {LISTING_BUDGET}): shorten a "
        'description, or set the skill to "name-only" or "user-invocable-only" in skillOverrides'
    )


def test_skills_have_name_matching_folder_and_description() -> None:
    bad = [p.parent.name for p in skill_files() if frontmatter(p).get("name") != p.parent.name]
    bad += [p.parent.name for p in skill_files() if not frontmatter(p).get("description")]
    assert bad == []


def test_vendored_skills_are_present() -> None:
    manifest = tomllib.loads((CLAUDE / "skills.toml").read_text(encoding="utf-8"))
    vendored = {Path(p).name for source in manifest["source"] for p in source["skills"]}
    missing = vendored - {p.parent.name for p in skill_files()}
    assert not missing, f"run `uv run python scripts/sync_skills.py` to fetch {sorted(missing)}"


def test_rules_load_only_for_matching_paths() -> None:
    unscoped = [p.name for p in (CLAUDE / "rules").glob("*.md") if "paths" not in frontmatter(p)]
    assert unscoped == []
