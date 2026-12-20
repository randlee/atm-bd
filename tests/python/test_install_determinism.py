import tomllib
from types import SimpleNamespace

import pytest
import tomlkit
from atm_bd import cli, plugins
from atm_bd.profile import CoreProfile


def configure(tmp_path, monkeypatch):
    source = tmp_path / "profile"
    scripts = source / "skills" / "example" / "scripts"
    scripts.mkdir(parents=True)
    (source / "profile.toml").write_text('version = "0.25.5"\n')
    (scripts / "hook.py").write_text('print("hook")\n')
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _, _repo: CoreProfile())
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _: "sand")
    dist = SimpleNamespace(metadata={"Name": "example-dist"}, version="0.25.5")
    monkeypatch.setattr(plugins, "entry_points", lambda **_: [SimpleNamespace(name="example", dist=dist)])
    return scripts


@pytest.mark.parametrize("had_prefix", [False, True])
def test_fresh_and_upgrade_installed_record_bytes_match(tmp_path, monkeypatch, had_prefix):
    configure(tmp_path, monkeypatch)
    fresh, upgraded = tmp_path / "fresh", tmp_path / "upgraded"
    fresh.mkdir()
    upgraded.mkdir()
    cli.install("example", upgraded)
    record = upgraded / ".atm-bd/installed.toml"
    document = tomlkit.parse(record.read_text())
    section = document["atm-bd"]
    section["version"] = "0.25.3"
    if had_prefix:
        section.pop("version")
        section["version"] = "0.25.4"
    else:
        del section["bead_prefix"]
    section["plugins"]["example"]["version"] = "0.25.3"
    record.write_text(tomlkit.dumps(document))
    cli.install("example", upgraded)
    cli.install("example", fresh)
    assert record.read_bytes() == (fresh / ".atm-bd/installed.toml").read_bytes()


def test_install_never_copies_or_records_bytecode(tmp_path, monkeypatch):
    scripts = configure(tmp_path, monkeypatch)
    cache = scripts / "__pycache__"
    cache.mkdir()
    (cache / "hook.cpython-311.pyc").write_bytes(b"different bytecode")
    (scripts / "standalone.pyc").write_bytes(b"bytecode")
    repo = tmp_path / "repo"
    repo.mkdir()
    cli.install("example", repo)
    old_cache = "skills/example/scripts/__pycache__/hook.cpython-311.pyc"
    record_path = repo / ".atm-bd/installed.toml"
    document = tomlkit.parse(record_path.read_text())
    old_manifest = document["atm-bd"]["plugins"]["example"]
    old_manifest["files"].append(old_cache)
    for harness in plugins.HARNESS_DIRS:
        path = repo / harness / old_cache
        path.parent.mkdir(parents=True)
        path.write_bytes(b"previous install")
        old_manifest["sha256"][f"{harness}/{old_cache}"] = plugins._sha256(path)
    record_path.write_text(tomlkit.dumps(document))
    cli.install("example", repo)
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    manifest = record["atm-bd"]["plugins"]["example"]
    assert all("__pycache__" not in path and not path.endswith(".pyc") for path in manifest["files"])
    assert all("__pycache__" not in path and not path.endswith(".pyc") for path in manifest["sha256"])
    assert all((repo / harness / old_cache).read_bytes() == b"previous install" for harness in plugins.HARNESS_DIRS)
    assert all(
        not (repo / harness / "skills/example/scripts/standalone.pyc").exists() for harness in plugins.HARNESS_DIRS
    )
