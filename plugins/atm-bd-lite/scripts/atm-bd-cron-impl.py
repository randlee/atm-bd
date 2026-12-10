"""Lite cron (diagrams/cron.d2): the shared pass dispatches each ready bead to the agent named in it."""

import os
from pathlib import Path

from atm_bd import atm as shared_atm, cron as shared_cron, cron_pass
from atm_bd.beads import Cache
from atm_bd_types import Assign, AssignVars, Refusal, Report, ReviewTarget, Stage

CRON_TIMEOUT_MS = 30000
TEMPLATE = {
    Stage.DEV: "dev_template",
    Stage.FIX: "dev_template",
    Stage.QA: "qa_template",
    Stage.LAND: "land_template",
}


def decide(facts, params, cache_factory=Cache.for_phase):
    cache = cache_factory(facts.phase)
    if isinstance(cache, Refusal):
        return [Report("cron:read", "cache", None, f"{facts.phase}: {cache.message()}")]
    try:
        key = facts.phase_file.key
        limits = shared_atm.read_task_limits(key("team"), facts.phase, Path.cwd())
        return cron_pass.run(
            cache,
            facts.tasks,
            lambda b, by_id: build(b, by_id, facts, params),
            limits,
            key("root"),
            facts.stack,
        )
    finally:
        cache.close_handle()


def build(bead, by_id, facts, params):
    name = TEMPLATE.get(bead.stage)
    if name is None:
        return None
    if not (template := params.text(name)):
        return Report(
            f"lite-cron:params:{bead.id}",
            "config",
            bead.id,
            f"Missing policy.toml {name}.",
        )
    review, layers = None, facts.stack.stack.layers if facts.stack else []
    if bead.stage in (
        Stage.QA,
        Stage.LAND,
    ):  # QA reviews its dev layer; land merges the top layer
        dev = by_id.get(bead.checked_bead or "")
        layer = (
            layers[-1]
            if bead.stage == Stage.LAND and layers
            else next((x for x in layers if dev and x.branch == dev.branch), None)
        )
        if (
            not (repo := key_repo(facts))
            or not layer
            or not layer.pr
            or not layer.branch
            or not layer.head
        ):
            return Report(
                f"lite-cron:review:{bead.id}",
                "config",
                bead.id,
                "Missing repo or layer data.",
            )
        review = ReviewTarget(repo, layer.pr, layer.branch, layer.head)
    return Assign(
        f"assign:{bead.id}",
        bead.assignee or "",
        bead.id,
        template,
        AssignVars(bead.id, facts.phase, facts.phase_file.profile, review),
    )


def key_repo(facts):
    return facts.phase_file.key("repo")


if __name__ == "__main__":
    shared_cron.main(
        decide, sync_timeout_seconds=shared_cron.sync_timeout_from_env(os.environ)
    )
