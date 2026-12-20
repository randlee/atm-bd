"""Version bumps do not resolve or change unrelated dependencies."""

import importlib.util
import sys
import tomllib
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "prerelease_tag.py"
SPEC = importlib.util.spec_from_file_location("prerelease_tag", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def source_tree(root):
    files = {
        "Cargo.toml": '[workspace.package]\nversion = "0.25.35"\n',
        "Cargo.lock": '[[package]]\nname = "atm-bd-types"\nversion = "0.25.35"\n\n[[package]]\nname = "other"\nversion = "0.25.35"\n',
        "pyproject.toml": '[project]\nname = "atm-bd"\nversion = "0.25.35"\n',
        "uv.lock": 'version = 1\n[[package]]\nname = "atm-bd"\nversion = "0.25.35"\nsource = { editable = "." }\n\n[[package]]\nname = "other"\nversion = "0.25.35"\n',
        "python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md": "---\nname: atm-bd-lite\nversion: 0.25.35\n---\nother version: 0.25.35\n",
        "python/atm_bd_lite/assets/profile.toml": 'name = "atm-bd-lite"\nversion = "0.25.35"\nlanguages = []\n',
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return files


def test_bump_updates_only_owned_versions(tmp_path, monkeypatch):
    before = source_tree(tmp_path)
    calls = []

    def run(*args):
        calls.append(args)
        if args[:3] == ("git", "rev-parse", "--show-toplevel"):
            return str(tmp_path)
        if args[:3] == ("git", "branch", "--show-current"):
            return "release-test"
        if args[:3] == ("git", "ls-remote", "--tags") and args[-1].endswith("v0.25.35"):
            return "occupied"
        return ""

    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module, "registry_has", lambda _url: False)
    monkeypatch.setattr(sys, "argv", ["prerelease_tag.py"])
    module.main()
    for name, old in before.items():
        expected = (
            old.replace("version: 0.25.35", "version: 0.25.36", 1)
            if name.endswith("/SKILL.md")
            else old.replace('version = "0.25.35"', 'version = "0.25.36"', 1)
        )
        assert (tmp_path / name).read_text() == expected
    assert (
        tomllib.loads((tmp_path / "Cargo.lock").read_text())["package"][0]["version"]
        == "0.25.36"
    )
    assert (
        tomllib.loads((tmp_path / "uv.lock").read_text())["package"][0]["version"]
        == "0.25.36"
    )
    assert not any(call[0] in {"cargo", "uv"} for call in calls)
    assert set(next(call[2:] for call in calls if call[:2] == ("git", "add"))) == {
        str(tmp_path / name) for name in before
    }


def test_bump_validates_all_files_before_writing(tmp_path):
    before = source_tree(tmp_path)
    (tmp_path / "uv.lock").write_text("version = 1\n")
    cargo = (tmp_path / "Cargo.toml").read_text()
    match = module.re.search(
        r'(?ms)^\[workspace\.package\]\n.*?^version = "(\d+)\.(\d+)\.(\d+)"', cargo
    )
    with pytest.raises(SystemExit, match="uv.lock"):
        module.bump_files(tmp_path, cargo, match, "0.25.35", "0.25.36", "0.25.36")
    for name in set(before) - {"uv.lock"}:
        assert (tmp_path / name).read_text() == before[name]


def test_real_version_files_remain_consistent_after_bump(tmp_path):
    import shutil

    root = SCRIPT.parents[1]
    names = (
        "Cargo.toml",
        "Cargo.lock",
        "pyproject.toml",
        "uv.lock",
        "python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md",
        "python/atm_bd_lite/assets/profile.toml",
    )
    for name in names:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    cargo = (tmp_path / "Cargo.toml").read_text()
    match = module.re.search(
        r'(?ms)^\[workspace\.package\]\n.*?^version = "(\d+)\.(\d+)\.(\d+)"', cargo
    )
    assert match
    old_wheel = tomllib.loads((tmp_path / names[2]).read_text())["project"]["version"]
    crate_version = f"{match.group(1)}.{match.group(2)}.{int(match.group(3)) + 1}"
    major, minor, patch = map(int, old_wheel.split("."))
    wheel_version = f"{major}.{minor}.{patch + 1}"
    module.bump_files(tmp_path, cargo, match, old_wheel, crate_version, wheel_version)
    cargo_lock = tomllib.loads((tmp_path / "Cargo.lock").read_text())
    uv_lock = tomllib.loads((tmp_path / names[3]).read_text())
    assert (
        tomllib.loads((tmp_path / "Cargo.toml").read_text())["workspace"]["package"][
            "version"
        ]
        == crate_version
    )
    assert (
        next(p for p in cargo_lock["package"] if p["name"] == "atm-bd-types")["version"]
        == crate_version
    )
    assert (
        tomllib.loads((tmp_path / names[2]).read_text())["project"]["version"]
        == wheel_version
    )
    assert (
        next(p for p in uv_lock["package"] if p["name"] == "atm-bd")["version"]
        == wheel_version
    )
    assert f"\nversion: {wheel_version}\n" in (tmp_path / names[4]).read_text()
    assert tomllib.loads((tmp_path / names[5]).read_text())["version"] == wheel_version


def test_lite_asset_versions_match_cargo_version():
    root = SCRIPT.parents[1]
    cargo_version = tomllib.loads((root / "Cargo.toml").read_text())["workspace"][
        "package"
    ]["version"]
    skill = root / "python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md"
    skill_version = module.re.search(
        r"(?m)^version: ([^\s]+)$", skill.read_text()
    ).group(1)
    assets_version = tomllib.loads(
        (root / "python/atm_bd_lite/assets/profile.toml").read_text()
    )["version"]
    assert skill_version == assets_version == cargo_version
