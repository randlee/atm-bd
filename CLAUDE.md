All work in this repository is done through the `atm-bd-lite` profile: plan it with the `/atm-bd-lite` planning skill. All work is done through a phase, and its phase-end report is mandatory, even for closed or cancelled phases.

Start atm-bd phases in this repository with `python3 .github/scripts/phase_start.py --phase <phase>`.

Every GitHub comment, review, pull request description, and issue comment you post must end with a separate final line in this form, replacing both placeholders with your ATM identity and team: `-- <ATM_IDENTITY>@<ATM_TEAM>`.

## Upstream gaps
Code that works around a missing feature or a bug in an upstream tool (sc-compose, atm-core, sc-observability) links a GitHub issue filed on that tool's repo, in a comment at the workaround, and the issue is filed in the same PR. A PR with an unlinked workaround is not approved. Delete the workaround when the upstream release that fixes it lands.

## Removal reviews
Removal reviews for line-budget overruns use `.claude/agents/hexide-bd-reviewer.md` in aggressive mode.
