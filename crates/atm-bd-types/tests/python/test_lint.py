"""atm-bd lint: each check on a hand-built manifest, the --profile filter, and the CLI exit code."""

import hashlib
from pathlib import Path

from atm_bd import cli
from atm_bd.lint import lint


def _repo(tmp_path: Path, files: dict[str, dict[str, str]]) -> Path:
    """files: profile -> {repo path: text}. Writes each file and records it with its hash in installed.toml."""
    lines = ['[atm-bd]\nversion = "0"\n']
    for profile, paths in files.items():
        lines.append(f'[atm-bd.plugins.{profile}]\nversion = "1"\n[atm-bd.plugins.{profile}.sha256]\n')
        for rel, text in paths.items():
            (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / rel).write_text(text)
            lines.append(f'"{rel}" = "{hashlib.sha256(text.encode()).hexdigest()}"\n')
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/installed.toml").write_text("".join(lines))
    return tmp_path


def test_clean_repo_has_no_findings(tmp_path: Path) -> None:
    repo = _repo(
        tmp_path,
        {"p": {".claude/skills/p/SKILL.md": "use templates/a.md.j2", ".claude/skills/p/templates/a.md.j2": "x"}},
    )
    assert lint(repo) == []


def test_missing_edited_and_unrecorded_files(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"p": {".claude/skills/p/a.md": "a", ".claude/skills/p/b.md": "b"}})
    (repo / ".claude/skills/p/a.md").unlink()
    (repo / ".claude/skills/p/b.md").write_text("changed")
    (repo / ".claude/skills/p/stray.md").write_text("s")
    (repo / ".beads/formulas").mkdir(parents=True)
    (repo / ".beads/formulas/local.formula.toml").write_text("not installed by atm-bd")
    assert lint(repo) == [
        ".claude/skills/p/a.md: recorded by p but missing. Fix: atm-bd install p",
        ".claude/skills/p/b.md: edited since the p install. Fix: change the profile source, reinstall p",
        ".claude/skills/p/stray.md: not recorded by p. Fix: delete it or add it to p",
    ]


def test_user_owned_policy_and_registry_may_change(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"p": {".claude/skills/p/policy.toml": "a", ".claude/agents/registry.yaml": "a"}})
    (repo / ".claude/skills/p/policy.toml").write_text("dev_agent = 'me'")
    (repo / ".claude/agents/registry.yaml").write_text("me: {}")
    assert lint(repo) == []


def test_reference_must_exist_in_repo(tmp_path: Path) -> None:
    text = "render .claude/skills/atm-beads/templates/pr.md.j2, see GRAPH.md, run $HERE/x.sh, write out.json"
    repo = _repo(tmp_path, {"p": {".claude/skills/p/SKILL.md": text, ".claude/skills/p/GRAPH.md": "g"}})
    missing = ".claude/skills/atm-beads/templates/pr.md.j2"
    assert lint(repo) == [
        f".claude/skills/p/SKILL.md: names {missing}, which is not in the repo. Fix: correct the path or install it"
    ]


def test_j2_front_matter_references_are_not_linted(tmp_path: Path) -> None:
    template = """---
name: example
format: markdown
required_variables: [source]
metadata:
  examples: {default: {source: src/example.py}}
---
This body does not reference a source file.
"""
    repo = _repo(tmp_path, {"p": {".claude/skills/p/example.md.j2": template}})
    assert lint(repo) == []


def test_j2_body_references_are_linted(tmp_path: Path) -> None:
    template = """---
name: example
format: markdown
required_variables: [source]
metadata:
  examples: {default: {source: src/example.py}}
---
See src/example.py.
"""
    repo = _repo(tmp_path, {"p": {".claude/skills/p/example.md.j2": template}})
    assert lint(repo) == [
        ".claude/skills/p/example.md.j2: names src/example.py, which is not in the repo. Fix: correct the path or install it"
    ]


def test_j2_body_bare_missing_template_is_linted(tmp_path: Path) -> None:
    template = "---\nname: example\nformat: markdown\n---\nSee missing-template.j2.\n"
    repo = _repo(tmp_path, {"p": {".claude/skills/p/example.md.j2": template}})
    assert lint(repo) == [
        ".claude/skills/p/example.md.j2: names missing-template.j2, which is not in the repo. Fix: correct the path or install it"
    ]


def test_same_file_under_two_profiles(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"a": {".claude/skills/a/t.j2": "same"}, "b": {".claude/skills/b/t.j2": "same"}})
    assert lint(repo) == [
        ".claude/skills: the same file is installed by a, b. Fix: install it once under .claude/skills/atm-beads/"
    ]


def test_unlisted_beads_formulas_are_ignored(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"p": {".claude/skills/p/SKILL.md": "s"}})
    (repo / ".beads/formulas").mkdir(parents=True)
    (repo / ".beads/formulas/w.formula.toml.j2").write_text("f")
    assert lint(repo) == []


def test_profile_filter_and_unknown_profile(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"a": {".claude/skills/a/x.md": "x"}, "b": {".claude/skills/b/y.md": "y"}})
    (repo / ".claude/skills/a/x.md").unlink()
    assert lint(repo, "b") == []
    assert lint(repo, "a") == [".claude/skills/a/x.md: recorded by a but missing. Fix: atm-bd install a"]
    assert lint(repo, "c") == [".atm-bd/installed.toml: profile c is not installed. Fix: atm-bd install c"]


def test_cli_exit_code(tmp_path: Path, capsys) -> None:
    repo = _repo(tmp_path, {"p": {".claude/skills/p/a.md": "a"}})
    assert cli.main(["lint", "--repo", str(repo)]) == 0
    (repo / ".claude/skills/p/a.md").write_text("b")
    assert cli.main(["lint", "--repo", str(repo), "--profile", "p"]) == 1
    assert "edited since the p install" in capsys.readouterr().out
