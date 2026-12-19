#!/usr/bin/env python3
"""ATM's single launcher for profile routes and cron modules."""
# ADR-ABD-0010: one core router entry registered once per hook and phase

import contextlib
import io
import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

TIMEOUT_MS = 2500
CRON_TIMEOUT_MS = 30000


def worker(raw, module=None):
    hook = (envelope := json.loads(raw)).get("hook", "")
    if module is None and hook.startswith("cron."):
        module = next(iter(envelope.get("request", {}).get("args", [])), None)
    if module and not Path(module).is_absolute():  # package-relative, so no versioned env path is registered
        module = str(Path(__import__(module.split("/")[0]).__file__).parent.parent / module)
    if hook == "doctor":
        from atm_bd import phase, plugins
        from atm_bd.models.route_contract import profile_modules
        from atm_bd.profile import route_table

        config = phase._raw(Path.cwd() / ".atm-bd" / f"phase-{envelope.get('phase', '')}.toml")
        profile = config.get("plugin", {}).get("profile") if isinstance(config, dict) else None
        root = plugins.profile_root(profile) if profile else None
        findings = []
        if root and isinstance(profile, str):
            source = root if (root / "scripts").is_dir() else root / "skills" / profile
            table = route_table(root, profile)
            with profile_modules(source / "scripts", [row["model"] for row in table]):
                for script in dict.fromkeys(row["script"] for row in table):
                    doctor = runpy.run_path(str(source / script)).get("doctor")
                    if callable(doctor):
                        report = doctor()
                        if isinstance(report, dict):
                            findings.extend(report.get("findings", []))
                    else:
                        findings.append({"severity": "warning", "message": f"{script}: doctor not implemented"})
        return json.dumps({"success": True, "message": "ok", "findings": findings})
    if module and module != hook and hook.startswith("cron."):
        sys.stdin = io.StringIO(raw)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runpy.run_path(module, run_name="__main__")
        reply = json.loads(out.getvalue())
        if not isinstance(reply, dict) or (
            not isinstance(reply.get("stop"), bool)
            if hook == "cron.stop"
            else reply.get("result") not in ("pass-through", "not-applicable", "handled", "refused")
        ):
            raise ValueError("cron returned an invalid reply")
        return json.dumps(reply)
    from atm_bd_types import Hook, HookReply, HookRequest, Refusal

    from atm_bd.routes import route

    req = HookRequest.parse(raw)
    reply = req if isinstance(req, Refusal) else route(req, hook, Path.cwd())
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    if not isinstance(reply, HookReply):
        raise TypeError("handler must return HookReply or Refusal")
    return reply.to_json(None if isinstance(req, Refusal) else getattr(Hook, req.hook.upper().replace(".", "_")))


def main():
    raw = sys.stdin.read()
    envelope = {}
    try:
        envelope = json.loads(raw)
        if sys.argv[1:2] != ["--worker"]:
            helper = Path(__file__).with_name("profile-python.py")
            if not helper.is_file():
                helper = Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"
            owner = runpy.run_path(str(helper))
            cwd = Path.cwd()
            primary = owner["repo_root"](cwd)  # ADR-ABD-0001: atm-bd uses its primary checkout
            phase_file = Path(".atm-bd") / f"phase-{envelope.get('phase', '')}.toml"
            root = primary if (primary / phase_file).is_file() else cwd
            text = (root / phase_file).read_text()
            plugin = re.search(r"(?ms)^\[plugin\]\s*$(.*?)(?=^\[|\Z)", text)
            found = re.search(r'^profile\s*=\s*["\']([^"\']+)', plugin.group(1), re.MULTILINE) if plugin else None
            if not found:
                raise ValueError("phase file needs a plugin profile")
            profile = found.group(1)
            python = str(owner["selected"](root, profile))  # ADR-ABD-0010: re-executes under the profile's Python
            result = subprocess.run(
                [python, "-Im", "atm_bd.route_hook", "--worker", *sys.argv[1:]],
                cwd=root,
                input=raw,
                capture_output=True,
                text=True,
                check=True,
            )
            print(result.stdout.strip())
            return
        hook = envelope.get("hook")
        module = next((arg for arg in sys.argv[2:] if arg != hook), None)
        print(worker(raw, module))
    except BaseException as error:  # noqa: BLE001 - hooks must always return a protocol reply
        message = f"hook failed: {error}; retry"
        kind = envelope.get("hook") if isinstance(envelope, dict) else None
        if kind == "doctor":
            reply = {"success": False, "message": message, "findings": []}
        elif kind == "cron.stop":
            reply = {"stop": False, "cron-output": [{"kind": "error", "body": message}]}
        else:
            reply = {"result": "refused", "message": message}
        print(json.dumps(reply))


if __name__ == "__main__":
    main()
