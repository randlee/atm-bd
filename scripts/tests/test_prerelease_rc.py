"""Release-candidate (X.Y.Z-rc.N) support in the prerelease flow."""

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TAG = load("prerelease_tag", "scripts/prerelease_tag.py")
HELPER = load("prerelease_helper", ".claude/skills/prerelease/scripts/prerelease.py")


@pytest.mark.parametrize(
    ("used", "expected"),
    [(set(), "0.25.0-rc.1"), ({"0.25.0-rc.1", "0.25.0-rc.2"}, "0.25.0-rc.3")],
)
def test_release_candidate_takes_first_unused_number(used, expected):
    assert TAG.release_candidate("0.25.0-rc.1", used.__contains__) == expected


def test_release_candidate_refuses_a_released_version():
    with pytest.raises(SystemExit, match="already released"):
        TAG.release_candidate("0.25.0-rc.1", {"0.25.0"}.__contains__)


def checkout(tmp_path, monkeypatch, cargo, wheel, used=()):
    (tmp_path / "Cargo.toml").write_text(f'[workspace.package]\nversion = "{cargo}"\n')
    package = tmp_path / "crates/atm-bd-types"
    package.mkdir(parents=True)
    (package / "pyproject.toml").write_text(f'[project]\nversion = "{wheel}"\n')
    calls = []

    def run(*args):
        calls.append(args)
        if args[1:3] == ("rev-parse", "--show-toplevel"):
            return str(tmp_path)
        if args[1:3] == ("branch", "--show-current"):
            return "prerelease/rc"
        return ""

    monkeypatch.setattr(TAG, "run", run)
    monkeypatch.setattr(
        TAG,
        "registry_has",
        lambda url: any(url.endswith((f"/{v}", f"/{v}/json")) for v in used),
    )
    monkeypatch.setattr("sys.argv", ["prerelease_tag.py"])
    return calls


def test_tag_script_tags_the_checked_out_candidate_without_a_commit(
    tmp_path, monkeypatch
):
    calls = checkout(tmp_path, monkeypatch, "0.25.0-rc.1", "0.25.0-rc.1")
    TAG.main()
    assert ("git", "push", "origin", "refs/tags/prerelease/v0.25.0-rc.1") in calls
    assert not any(call[1] == "commit" for call in calls)


def test_tag_script_advances_a_used_candidate_in_both_files(tmp_path, monkeypatch):
    calls = checkout(
        tmp_path, monkeypatch, "0.25.0-rc.1", "0.25.0-rc.1", used=["0.25.0-rc.1"]
    )
    TAG.main()
    assert 'version = "0.25.0-rc.2"' in (tmp_path / "Cargo.toml").read_text()
    assert (
        'version = "0.25.0-rc.2"'
        in (tmp_path / "crates/atm-bd-types/pyproject.toml").read_text()
    )
    assert ("git", "push", "origin", "refs/tags/prerelease/v0.25.0-rc.2") in calls


def test_tag_script_still_patch_bumps_a_used_stable_version(tmp_path, monkeypatch):
    calls = checkout(tmp_path, monkeypatch, "0.24.0", "0.24.0", used=["0.24.0"])
    TAG.main()
    assert 'version = "0.24.1"' in (tmp_path / "Cargo.toml").read_text()
    assert ("git", "push", "origin", "refs/tags/prerelease/v0.24.1") in calls


def test_tag_script_refuses_candidate_versions_that_differ(tmp_path, monkeypatch):
    calls = checkout(tmp_path, monkeypatch, "0.25.0-rc.1", "0.25.0")
    with pytest.raises(SystemExit, match="versions differ"):
        TAG.main()
    assert not any(call[1] in ("push", "commit") for call in calls)


@pytest.mark.parametrize(
    ("version", "valid"),
    [
        ("0.25.0", True),
        ("0.25.0-rc.1", True),
        ("0.25.0rc1", False),
        ("0.25.0-rc.", False),
        ("0.25.0-beta.1", False),
    ],
)
def test_helper_and_archive_workflow_accept_the_same_versions(version, valid):
    workflow = (ROOT / ".github/workflows/prerelease-archive.yml").read_text()
    pattern = re.search(r'\[\[ "\$version" =~ (\S+) \]\]', workflow).group(1)
    assert bool(re.search(pattern, version)) is valid
    if valid:
        assert HELPER.parse_version(version) == version
    else:
        with pytest.raises(SystemExit):
            HELPER.parse_version(version)


def test_helper_matches_pep440_asset_names_for_a_candidate():
    names = {
        "atm_bd-0.25.0rc1-cp311-abi3-macosx_11_0_arm64.whl",
        "atm_bd-0.25.0rc1.tar.gz",
    }
    wheels, sdists = HELPER.distribution_assets(names, "atm-bd", "0.25.0-rc.1")
    assert wheels == ["atm_bd-0.25.0rc1-cp311-abi3-macosx_11_0_arm64.whl"]
    assert sdists == ["atm_bd-0.25.0rc1.tar.gz"]
