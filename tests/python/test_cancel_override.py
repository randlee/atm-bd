from types import SimpleNamespace

from atm_bd import cli


def test_cancel_cli_calls_profile_override(tmp_path, monkeypatch):
    calls = []
    ctx = SimpleNamespace(beads_repo=tmp_path)

    class CustomProfile:
        def cancel(self, context, reason):
            calls.append((context, reason))

    config = SimpleNamespace(phase="p", plugin=SimpleNamespace(profile="custom"))
    monkeypatch.setattr(cli, "_config", lambda name, cwd: (config, tmp_path))
    monkeypatch.setattr(
        cli, "_load_profile", lambda actual, repo: SimpleNamespace(profile=CustomProfile(), context=ctx)
    )
    assert cli.main(["cancel", "--phase", "p", "--reason", "superseded"]) == 0
    cli.cancel("p", "second", cwd=tmp_path, runner=lambda *_args, **_kwargs: None)
    assert calls == [(ctx, "superseded"), (ctx, "second")]


def test_cancel_cli_dispatches_to_default_profile(tmp_path, monkeypatch):
    from atm_bd import profile

    calls, runners = [], []
    config = SimpleNamespace(phase="p", plugin=SimpleNamespace(profile="default"))
    ctx = SimpleNamespace(config=config, beads_repo=tmp_path)
    beads = [
        {"id": "p-root", "status": "open"},
        {"id": "p-work", "status": "open"},
        {"id": "p-report", "status": "open", "metadata": {"action": "phase_report"}},
    ]

    class FakeBd:
        def __init__(self, repo, *, runner=None):
            assert repo == tmp_path
            runners.append(runner)

        def phase(self, phase):
            assert phase == "p"
            return beads

        def run(self, args):
            calls.append(args)

    monkeypatch.setattr(cli, "_config", lambda name, cwd: (config, tmp_path))
    monkeypatch.setattr(
        cli, "_load_profile", lambda actual, repo: SimpleNamespace(profile=profile.CoreProfile(), context=ctx)
    )
    monkeypatch.setattr(profile.phase, "_raw", lambda path: {"root": "p-root"})
    monkeypatch.setattr(profile, "Bd", FakeBd)
    cli.cancel("p", "obsolete", cwd=tmp_path)
    injected_runner = lambda *_args, **_kwargs: None
    cli.cancel("p", "obsolete", cwd=tmp_path, runner=injected_runner)
    monkeypatch.setattr(cli, "_load_profile", lambda actual, repo: SimpleNamespace(profile=object(), context=ctx))
    cli.cancel("p", "obsolete", cwd=tmp_path, runner=injected_runner)
    assert calls == [["close", "p-work", "--reason", "Cancelled: obsolete", "--json"]] * 3
    assert runners == [None, injected_runner, injected_runner]
