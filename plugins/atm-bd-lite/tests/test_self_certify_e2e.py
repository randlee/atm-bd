"""Exercise the installed close hook against a deterministically blocked bd."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from atm_bd import route_hook


@pytest.mark.parametrize("stage", ["dev", "qa"])
def test_real_close_timeout_then_self_certify_without_bd(tmp_path, stage):
    if os.environ.get("ATM_TEST_ISOLATED") != "1":
        pytest.skip("real ATM close requires a dedicated isolated container account")
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    bd = os.environ.get("ATM_TEST_BD") or shutil.which("bd")
    if not atm or not bd:
        pytest.skip(
            "ATM_TEST_ATM and ATM_TEST_BD or their PATH equivalents are required"
        )
    repo, runtime = tmp_path / "repo", tmp_path / "runtime"
    repo.mkdir()
    runtime.mkdir(mode=0o700)
    team = "d23test" + uuid.uuid4().hex[:10]
    lead, worker = team + "lead", team + "worker"
    bead = f"d23-phase-{team}.1"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BEADS_", "DOLT_", "BD_"))
    }
    env.update(
        HOME=str(tmp_path),
        ATM_HOME=str(tmp_path),
        XDG_RUNTIME_DIR=str(runtime),
        ATM_TEAM=team,
        ATM_IDENTITY=lead,
        BEADS_ACTOR=lead,
    )

    def run(args, *, actor=lead, check=True):
        return subprocess.run(
            args,
            cwd=repo,
            env={**env, "ATM_IDENTITY": actor},
            text=True,
            capture_output=True,
            check=check,
            timeout=45,
        )

    members = []
    registered = False
    fifo = tmp_path / "bd-block"
    try:
        run(["git", "init", "-q"])
        run(["git", "config", "user.name", "Test"])
        run(["git", "config", "user.email", "test@example.test"])
        init = [bd, "init", "--non-interactive", "--prefix", "d23", "--json"]
        if not os.environ.get("ATM_TEST_BD"):
            init.insert(2, "--proxied-server")
        run(init)
        for name in (lead, worker):
            run([atm, "teams", "add-member", team, name, "--json"])
            members.append(name)
        for name in ("sc-gh-stack", "sc-gh-stack-view"):
            skill = repo / ".claude/skills" / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("# Test skill\n")
        run(
            [
                sys.executable,
                "-m",
                "atm_bd",
                "install",
                "atm-bd-lite",
                "--repo",
                str(repo),
            ]
        )
        run(
            [
                bd,
                "create",
                "--id",
                bead,
                "--title",
                "Self certify test",
                "--assignee",
                worker,
                "-l",
                f"phase-{team},stage:{stage}",
                "--json",
            ]
        )
        run(
            [
                atm,
                "task",
                "assign",
                f"{worker}@{team}",
                "temporary integration test",
                "--task-id",
                bead,
                "--json",
            ]
        )
        run([atm, "task", "start", bead, "--json"], actor=worker)
        phase = repo / ".atm-bd" / f"phase-{team}.toml"
        phase.write_text(
            f'phase = "{team}"\nteam = "{team}"\nphase-lead = "{lead}"\nroot = "d23-phase-{team}"\n[plugin]\nprofile = "atm-bd-lite"\n'
        )
        template_name = "dev-close.md.j2" if stage == "dev" else "qa-pass.md.j2"
        template = repo / ".atm-bd/atm-bd-lite/templates" / template_name
        template.write_text(
            (
                Path(__file__).resolve().parents[1] / "templates" / template_name
            ).read_text()
        )
        stub_dir = tmp_path / "stub-bin"
        stub_dir.mkdir()
        os.mkfifo(fifo)
        marker = tmp_path / "bd-calls"
        ready = tmp_path / "child-ready"
        os.mkfifo(ready)
        stub = stub_dir / "bd"
        # The child signals after acquiring the worker's stdout, so the parent
        # cannot enter its blocked read before the inherited pipe is held open.
        stub.write_text(
            f'#!/bin/sh\nprintf "called\\n" >> {shlex.quote(str(marker))}\n'
            f'(exec 3> /proc/$PPID/fd/1; printf "ready\\n" > {shlex.quote(str(ready))}; '
            f"exec cat {shlex.quote(str(fifo))} >&3) &\n"
            f"IFS= read -r child_ready < {shlex.quote(str(ready))}\nexec cat {shlex.quote(str(fifo))}\n"
        )
        stub.chmod(0o755)
        worker_python = tmp_path / "python"
        worker_python.write_text(
            f'#!/bin/sh\nexport PATH={shlex.quote(str(stub_dir))}:"$PATH"\nexec {shlex.quote(sys.executable)} "$@"\n'
        )
        worker_python.chmod(0o755)
        helper = repo / ".claude/skills/atm-beads/scripts/profile-python.py"
        helper.write_text(
            f"def selected(repo, profile): return {str(worker_python)!r}\n"
        )
        run(
            [
                atm,
                "hook",
                "register",
                "task.close",
                "--phase",
                team,
                "--cwd",
                str(repo),
                "--module",
                str(Path(route_hook.__file__).resolve()),
                "--json",
            ]
        )
        registered = True
        values = {
            "phase": team,
            "branch": "test",
            "head": "a" * 40,
            "pr": "42",
            "base": "develop",
        }
        if stage == "qa":
            values = {
                "phase": team,
                "sprint": bead,
                "sha": "a" * 40,
                "warning": "",
                "identity": worker,
                "team": team,
            }
        variables = tmp_path / "vars.json"
        variables.write_text(json.dumps(values))
        close = [
            atm,
            "task",
            "close",
            bead,
            "completed",
            "--template",
            str(template),
            "--vars",
            str(variables),
            "--json",
        ]
        for attempt in range(2):
            plain = run(close, actor=worker, check=False)
            print(f"plain close {attempt + 1}: {plain.stderr.strip()}")
            assert plain.returncode != 0
            # ATM emits a generic timeout code: https://github.com/randlee/atm-core/issues/2724
            assert "HOOK.TIMEOUT" in plain.stderr
            assert len(marker.read_text().splitlines()) == attempt + 1
        values["certify"] = f"I certify bead {bead} is closed"
        variables.write_text(json.dumps(values))
        certified = run(close, actor=worker)
        print(f"self-certified close: {certified.stdout.strip()}")
        assert json.loads(certified.stdout)["task_id"] == bead
        assert len(marker.read_text().splitlines()) == 2
    finally:
        if fifo.exists():
            try:
                fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
            except OSError:
                pass
            else:
                os.close(fd)
        if registered:
            run(
                [atm, "hook", "disable", "--phase", team, "task.close", "--json"],
                check=False,
            )
        for name in reversed(members):
            run([atm, "teams", "remove-member", team, name, "--json"], check=False)
        if not os.environ.get("ATM_TEST_BD"):
            run([bd, "dolt", "stop"], check=False)
