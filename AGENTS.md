Every GitHub comment, review, pull request description, and issue comment you post must end with a separate final line in this form, replacing both placeholders with your ATM identity and team: `-- <ATM_IDENTITY>@<ATM_TEAM>`.

## Upstream gaps
Code that works around a missing feature or a bug in an upstream tool (sc-compose, atm-core, beads, sc-config) links a GitHub issue filed on that tool's repo, in a comment at the workaround, and the issue is filed in the same PR. A PR with an unlinked workaround is not approved. Delete the workaround when the upstream release that fixes it lands.
