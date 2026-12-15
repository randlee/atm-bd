from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from .hook_support import FakeBd, bead, load, refused, reply_json, request, setup_phase

SHA = "0123456789abcdef0123456789abcdef01234567"


def invoke(
    tmp_path,
    stage,
    rows,
    *,
    values=None,
    outcome="completed",
    status="closed",
    caller="dev",
    configured=True,
):
    if configured:
        setup_phase(tmp_path)
    else:
        (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    rows.setdefault("t1", [bead(stage, status=status, assignee=caller)])
    runner = FakeBd(rows)
    reply = reply_json(
        load("atm-bd-task-hook-impl.py"),
        request("task.close", caller=caller, outcome=outcome, values=values),
        tmp_path,
        runner,
    )
    return reply, runner


@pytest.mark.parametrize(
    "stage,key", [("stage:dev", "head"), ("stage:fix", "sha"), ("stage:land", "head")]
)
def test_commit_stages_require_valid_evidence_and_close(stage, key, tmp_path):
    reply, _ = invoke(tmp_path, stage, {}, values={key: SHA})
    actions = reply["atm-action"]
    assert [action["command"] for action in actions] == ["task.close", "cron.trigger"]


@pytest.mark.parametrize("stage", ["stage:dev", "stage:fix", "stage:land"])
@pytest.mark.parametrize("head", [None, "not-a-commit"])
def test_commit_stage_refuses_missing_or_invalid_evidence(stage, head, tmp_path):
    reply, _ = invoke(tmp_path, stage, {}, values={"head": head})
    refused(reply, "FIX_EVIDENCE")


@pytest.mark.parametrize("stage", ["stage:triage", "stage:audit"])
def test_report_stages_close_without_evidence(stage, tmp_path):
    reply, _ = invoke(tmp_path, stage, {})
    assert reply["result"] == "handled"


def test_qa_template_json_vars_are_accepted_by_close_hook(tmp_path):
    template = Path(__file__).resolve().parents[1] / "templates" / "qa.xml.j2"
    lines = [line.strip() for line in template.read_text(encoding="utf-8").splitlines()]
    ids_line = next(line for line in lines if line.startswith("IDS=$(jq"))
    assignment = next(line for line in lines if line.startswith("FINDINGS_VARS="))
    write_vars = next(
        line
        for line in lines
        if line.startswith("jq -c --arg sha") and "findings:.findings" in line
    )
    findings = tmp_path / "findings.json"
    findings.write_text(
        json.dumps(
            {
                "findings": [
                    {
                        "id": ident,
                        "severity": "minor",
                        "category": "correctness",
                        "refs": ["a.py:1"],
                        "issue": "issue",
                        "required_correction": "fix",
                        "reviewer": "qa",
                        "reviewer_display": "qa",
                    }
                    for ident in ("f1", "f2")
                ]
            }
        )
    )
    script = "\n".join(
        [
            f"SHA='{SHA}'",
            "TASK_ID='task'",
            f"TMPDIR='{tmp_path}'",
            f"FINDINGS_FILE='{findings}'",
            "WARNING=''",
            "ATM_IDENTITY='qa'",
            "ATM_TEAM='team'",
            ids_line,
            assignment,
            write_vars,
            'cat "$FINDINGS_VARS"',
        ]
    )
    rendered = subprocess.run(
        ["bash", "-euc", script], check=True, capture_output=True, text=True
    )
    values = json.loads(rendered.stdout)

    qa = bead("stage:qa", sprint_bead="sprint")
    rows = {
        "t1": [qa],
        "sprint": [{"dependencies": []}],
        "f1": [{"metadata": {"severity": "minor"}}],
        "f2": [{"metadata": {"severity": "minor"}}],
    }
    reply, runner = invoke(tmp_path, "stage:qa", rows, values=values)

    assert values["ids"] == ["f1", "f2"]
    assert reply["result"] == "handled"
    assert runner.calls == [
        ["bd", "show", "t1", "--json"],
        ["bd", "show", "sprint", "f1", "f2", "--json"],
    ]


@pytest.mark.parametrize("ids", ["f1", 1, {"id": "f1"}, [""]])
def test_qa_refuses_ids_that_are_not_a_list_of_bead_ids(ids, tmp_path):
    reply, runner = invoke(tmp_path, "stage:qa", {}, values={"ids": ids})

    refused(reply, "FINDINGS_IDS_INVALID")
    assert "JSON array of bead IDs" in reply["message"]
    assert "--argjson ids" in reply["message"]
    assert [call[2] for call in runner.calls] == ["t1"]


def test_qa_pass_can_close_without_findings_ids(tmp_path):
    reply, runner = invoke(
        tmp_path,
        "stage:qa",
        {
            "t1": [bead("stage:qa", sprint_bead="sprint")],
            "sprint": [{"dependencies": []}],
        },
    )

    assert reply["result"] == "handled", reply
    assert [call[2] for call in runner.calls] == ["t1", "sprint"]


def test_qa_accepts_existing_findings_and_a_linked_blocker(tmp_path):
    qa = bead("stage:qa", sprint_bead="sprint")
    rows = {
        "t1": [qa],
        "sprint": [{"dependencies": [{"depends_on_id": "f1", "type": "blocks"}]}],
        "f1": [{"metadata": {"severity": "blocking"}}],
        "f2": [{"metadata": {"severity": "minor"}}],
    }
    reply, runner = invoke(tmp_path, "stage:qa", rows, values={"ids": ["f1", "f2"]})
    assert reply["result"] == "handled"
    assert runner.calls == [
        ["bd", "show", "t1", "--json"],
        ["bd", "show", "sprint", "f1", "f2", "--json"],
    ]


def test_qa_accepts_blocker_from_real_bd_1_3_4_show_output(tmp_path):
    fixture = Path(__file__).parent / "fixtures/bd-1.3.4-sprint.json"
    sprint = json.loads(fixture.read_text())
    qa = bead("stage:qa", sprint_bead="egg-sprint")
    rows = {
        "t1": [qa],
        "egg-sprint": sprint,
        "egg-f1": [{"metadata": {"severity": "blocking"}}],
    }
    reply, _ = invoke(tmp_path, "stage:qa", rows, values={"ids": ["egg-f1"]})
    assert reply["result"] == "handled", reply
    sprint[0]["dependencies"][0]["depends_on_id"] = None
    reply, _ = invoke(tmp_path, "stage:qa", rows, values={"ids": ["egg-f1"]})
    assert reply["result"] == "handled", reply
    sprint[0]["dependencies"][0]["dependency_type"] = "related"
    reply, _ = invoke(tmp_path, "stage:qa", rows, values={"ids": ["egg-f1"]})
    refused(reply, "FINDINGS_NOT_POURED")


@pytest.mark.parametrize(
    "rows,ident",
    [
        ({"sprint": [{"dependencies": []}]}, "missing"),
        (
            {
                "sprint": [{"dependencies": []}],
                "f1": [{"metadata": {"severity": "blocking"}}],
            },
            "f1",
        ),
    ],
)
def test_qa_refuses_missing_findings_or_unlinked_blockers(rows, ident, tmp_path):
    rows["t1"] = [bead("stage:qa", sprint_bead="sprint")]
    reply, _ = invoke(tmp_path, "stage:qa", rows, values={"ids": [ident]})
    refused(reply, "FINDINGS_NOT_POURED")


def test_close_refuses_open_bead(tmp_path):
    reply, _ = invoke(tmp_path, "stage:triage", {}, status="in_progress")
    refused(reply, "BEAD_NOT_CLOSED")


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
def test_unclaimed_refused_or_cancelled_close_is_reissued(outcome, tmp_path):
    reply, _ = invoke(tmp_path, "stage:triage", {}, outcome=outcome, status="closed")
    assert reply["result"] == "handled"


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
def test_claimed_refused_or_cancelled_close_is_rejected(outcome, tmp_path):
    reply, _ = invoke(
        tmp_path, "stage:triage", {}, outcome=outcome, status="in_progress"
    )
    refused(reply, "BEAD_STILL_CLAIMED")


@pytest.mark.parametrize("labels,phase_file", [([], True), (["stage:dev"], False)])
def test_unrouted_or_unconfigured_close_is_not_applicable(labels, phase_file, tmp_path):
    rows = {"t1": [{**bead("stage:dev"), "labels": labels}]}
    reply, _ = invoke(tmp_path, "stage:dev", rows, configured=phase_file)
    assert reply["result"] == "not-applicable"


def test_bd_failure_and_invalid_request_are_refused(tmp_path):
    setup_phase(tmp_path)
    hook = load("atm-bd-task-hook-impl.py")
    runner = FakeBd({"t1": []}, failures={"t1"})
    refused(
        reply_json(hook, request("task.close"), tmp_path, runner), "CACHE_UNAVAILABLE"
    )
    refused(reply_json(hook, "{", tmp_path, FakeBd({})), "REQUEST_INVALID")


def test_fixes_task_can_close_while_children_keep_bead_open(tmp_path):
    setup_phase(tmp_path)
    hook = load("atm-bd-task-hook-impl.py")
    row = bead("stage:triage", status="open", assignee=None, hold_for_children=True)

    def runner(args, **kwargs):
        if list(args[:2]) == ["bd", "show"]:
            return subprocess.CompletedProcess(args, 0, json.dumps([row]), "")
        if list(args[:2]) == ["bd", "list"]:
            return subprocess.CompletedProcess(
                args, 0, json.dumps([{"id": "child", "status": "open"}]), ""
            )
        raise AssertionError(args)

    result = json.loads(
        hook.run(stdin=request("task.close"), cwd=tmp_path, runner=runner)
    )
    assert result["result"] == "handled"


def test_open_triage_without_fix_parent_flag_cannot_close_task(tmp_path):
    row = bead("stage:triage", status="open", assignee=None)
    setup_phase(tmp_path)
    hook = load("atm-bd-task-hook-impl.py")
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        if list(args[:2]) == ["bd", "show"]:
            return subprocess.CompletedProcess(args, 0, json.dumps([row]), "")
        if list(args[:2]) == ["bd", "list"]:
            return subprocess.CompletedProcess(
                args, 0, json.dumps([{"id": "child", "status": "open"}]), ""
            )
        raise AssertionError(args)

    result = json.loads(
        hook.run(stdin=request("task.close"), cwd=tmp_path, runner=runner)
    )
    refused(result, "BEAD_NOT_CLOSED")
    assert not any(args[:2] == ("bd", "list") for args in calls)


@pytest.mark.parametrize("fail_update", [False, True])
def test_dev_close_updates_qa_metadata_before_closing(tmp_path, fail_update):
    import os

    template = Path(__file__).resolve().parents[1] / "templates/dev.xml.j2"
    text = template.read_text()
    anchor = text.index("QA=$(printf '%s' \"$ROW\"")
    start = text.rfind("```bash\n", 0, anchor) + len("```bash\n")
    end = text.index("```", start)
    block = text[start:end].replace(
        "{{ templates | string | cdata_escape }}", "/wheel/templates"
    )
    block = "set -euo pipefail\n" + block[block.index("QA=$(printf") :]
    state = tmp_path / "qa.json"
    state.write_text(json.dumps({"metadata": {"keep": "value"}}))
    binary = tmp_path / "bin"
    binary.mkdir()
    fake_bd = binary / "bd"
    fake_bd.write_text("""#!/bin/sh
case "$1 $2" in
  "show dev") printf '%s\\n' '[{"metadata":{"qa_bead":"qa"}}]' ;;
  "show qa") printf '[%s]\\n' "$(cat "$STATE_FILE")" ;;
  "update qa") if [ "$FAIL_UPDATE" = 1 ]; then exit 1; fi; printf '{"metadata":%s}\\n' "$4" > "$STATE_FILE" ;;
  "close dev") : > "$CLOSE_FILE" ;;
  *) exit 2 ;;
esac
""")
    fake_bd.chmod(0o755)
    fake_atm = binary / "atm"
    fake_atm.write_text('#!/bin/sh\nprintf "%s\\n" "$*" > "$ATM_FILE"\n')
    fake_atm.chmod(0o755)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "STATE_FILE": str(state),
        "CLOSE_FILE": str(tmp_path / "closed"),
        "ATM_FILE": str(tmp_path / "atm-closed"),
        "PR_BASE": "develop",
        "FAIL_UPDATE": str(int(fail_update)),
        "REPO": "org/repo",
        "PR": "42",
        "BRANCH": "feature/x",
        "HEAD": SHA,
        "TASK_ID": "dev",
        "ROW": json.dumps({"metadata": {"qa_bead": "qa"}}),
        "SCRATCH": str(scratch),
    }
    result = subprocess.run(
        ["bash", "-c", block], env=env, capture_output=True, text=True, check=False
    )
    assert (result.returncode == 0) is not fail_update
    assert (tmp_path / "closed").exists() is not fail_update
    assert (tmp_path / "atm-closed").exists() is not fail_update
    assert (scratch / "dev-close.json").is_file() is not fail_update
    metadata = json.loads(state.read_text())["metadata"]
    if fail_update:
        assert metadata == {"keep": "value"}
    else:
        assert (
            f"--vars {scratch}/dev-close.json" in (tmp_path / "atm-closed").read_text()
        )
        assert metadata == {
            "keep": "value",
            "repo": "org/repo",
            "pr_number": 42,
            "branch": "feature/x",
            "commit": SHA,
        }
        subprocess.run(
            ["bash", "-c", block], env=env, capture_output=True, text=True, check=True
        )
        assert json.loads(state.read_text())["metadata"] == metadata


@pytest.mark.parametrize("fail_target", [None, "audit"])
def test_phase_pr_metadata_is_merged_into_all_downstream_beads(tmp_path, fail_target):
    import os

    template = Path(__file__).resolve().parents[1] / "templates/land-assignment.xml.j2"
    text = template.read_text()
    section = text.split("For Open phase PR, after creating", 1)[1]
    block = section.split("```", 2)[1]
    block = block.replace("{{ task_id | string | cdata_escape }}", "create")
    block = block.replace("{{ worktree_path | string | cdata_escape }}", str(tmp_path))
    for name in ("review", "audit", "complete"):
        (tmp_path / f"{name}.json").write_text(json.dumps({"metadata": {"keep": name}}))
    binary = tmp_path / "bin"
    binary.mkdir()
    scripts = {
        "bd": """#!/bin/sh
case "$1 $2" in
  "show create") printf '%s\\n' '[{"metadata":{"phase_review_bead":"review","findings_audit_bead":"audit","complete_pr_bead":"complete"}}]' ;;
  "show "*) printf '[%s]\\n' "$(cat "$STATE_DIR/$2.json")" ;;
  "update "*) if [ "${FAIL_TARGET:-}" = "$2" ]; then exit 1; fi; printf '{"metadata":%s}\\n' "$4" > "$STATE_DIR/$2.json" ;;
  *) exit 2 ;;
esac
""",
        "gh": """#!/bin/sh
case "$1 $2" in "repo view") echo org/repo;; "pr view") echo 42;; *) exit 2;; esac
""",
        "git": f"""#!/bin/sh
case "$3" in branch) echo integrate/phase;; rev-parse) echo {SHA};; *) exit 2;; esac
""",
    }
    for name, script in scripts.items():
        path = binary / name
        path.write_text(script)
        path.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "STATE_DIR": str(tmp_path),
        "FAIL_TARGET": fail_target or "",
    }
    for _ in range(2):
        result = subprocess.run(
            ["bash", "-c", block], env=env, capture_output=True, text=True, check=False
        )
        assert (result.returncode == 0) is (fail_target is None)
    if fail_target:
        assert json.loads((tmp_path / "complete.json").read_text())["metadata"] == {
            "keep": "complete"
        }
        return
    for name in ("review", "audit", "complete"):
        assert json.loads((tmp_path / f"{name}.json").read_text())["metadata"] == {
            "keep": name,
            "repo": "org/repo",
            "pr_number": 42,
            "branch": "integrate/phase",
            "commit": SHA,
        }


NEW_SHA = "fedcba9876543210fedcba9876543210fedcba98"


@pytest.mark.parametrize("mode", ["same", "moved", "conflict"])
def test_dev_close_rebases_onto_moved_top_and_leaves_stack_to_phase_lead(
    tmp_path, mode
):
    import os

    template = Path(__file__).resolve().parents[1] / "templates/dev.xml.j2"
    text = template.read_text()
    anchor = text.index("PR=$(gh pr list")
    start = text.rfind("```bash\n", 0, anchor) + len("```bash\n")
    end = text.index("```", start)
    block = text[start:end].replace(
        "{{ templates | string | cdata_escape }}", "/wheel/templates"
    )
    block = "set -euo pipefail\n" + block[block.index("PR=$(gh pr list") :]
    qa, calls, head = tmp_path / "qa.json", tmp_path / "calls", tmp_path / "head"
    qa.write_text("{}")
    head.write_text(SHA)
    binary = tmp_path / "bin"
    binary.mkdir()
    stack_meta = json.dumps(
        {"trunk": "develop", "layers": [{"branch": "feature/other-sprint"}]}
    )
    scripts = {
        "bd": f"""printf 'bd %s\\n' "$*" >> "$CALLS"
case "$1 $2" in
  "show stack") printf '[{{"metadata":%s}}]\\n' '{stack_meta}' ;;
  "show qa") printf '[{{"metadata":%s}}]\\n' "$(cat "$QA_FILE")" ;;
  "update qa") printf '%s' "$4" > "$QA_FILE" ;;
  "close dev") ;;
  *) exit 2 ;;
esac""",
        "gh": """printf 'gh %s\\n' "$*" >> "$CALLS"
case "$2" in
  list) printf '42\\n' ;;
  view) printf '%s\\n' "$FAKE_PR_BASE" ;;
  edit) ;;
  *) exit 2 ;;
esac""",
        "git": f"""shift 2
printf 'git %s\\n' "$*" >> "$CALLS"
case "$1" in
  rev-parse) cat "$HEAD_FILE" ;;
  fetch|push) ;;
  rebase)
    if [ "$2" = --abort ]; then exit 0; fi
    if [ "$MODE" = conflict ]; then exit 1; fi
    printf '%s' {NEW_SHA} > "$HEAD_FILE" ;;
  diff) printf 'src/a.py\\n' ;;
  *) exit 2 ;;
esac""",
        "atm": ":",
    }
    for name, body in scripts.items():
        (binary / name).write_text(f"#!/bin/sh\n{body}\n")
        (binary / name).chmod(0o755)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "QA_FILE": str(qa),
        "CALLS": str(calls),
        "HEAD_FILE": str(head),
        "MODE": mode,
        "FAKE_PR_BASE": "feature/other-sprint" if mode == "same" else "develop",
        "ROW": json.dumps({"metadata": {"qa_bead": "qa", "stack_bead": "stack"}}),
        "STACK": "stack",
        "LINT": f"printf 'lint\\n' >> {calls}",
        "BRANCH": "feature/x",
        "REPO": "org/repo",
        "WORKTREE": str(tmp_path),
        "TASK_ID": "dev",
        "SCRATCH": str(scratch),
        "ATM_IDENTITY": "dev",
    }
    result = subprocess.run(
        ["bash", "-c", block], env=env, capture_output=True, text=True, check=False
    )
    log = calls.read_text().splitlines()
    assert not any(line.startswith("bd update stack") for line in log)
    if mode == "conflict":
        assert result.returncode == 1
        assert "REBASE_CONFLICT" in result.stderr and "src/a.py" in result.stderr
        assert "Resolve the conflicts on this branch, then rerun the close." in (
            result.stderr
        )
        assert "git rebase --abort" in log
        assert not any(line.startswith(("git push", "gh pr edit")) for line in log)
        assert json.loads(qa.read_text()) == {}
        return
    assert result.returncode == 0, result.stderr
    moved = mode == "moved"
    assert ("git rebase origin/feature/other-sprint" in log) is moved
    assert ("lint" in log) is moved
    assert ("git push --force-with-lease origin HEAD:feature/x" in log) is moved
    assert ("gh pr edit 42 --base feature/other-sprint" in log) is moved
    assert json.loads(qa.read_text()) == {
        "repo": "org/repo",
        "pr_number": 42,
        "branch": "feature/x",
        "commit": NEW_SHA if moved else SHA,
    }
    close_vars = json.loads((scratch / "dev-close.json").read_text())
    assert close_vars["base"] == "feature/other-sprint"
