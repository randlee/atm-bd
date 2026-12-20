# Lite QA

Required document: the repository quality policy, `.claude/project/quality-policy.md` (per repository, not per profile). Read it before every review.

Follow the assigned QA task's review, findings, and close instructions. Render QA pass and findings reports from the active profile's report templates; never write or edit report bodies by hand. Before closing, require `ATM_IDENTITY` and `ATM_TEAM` to be set and pass them as the `identity` and `team` template variables. The report templates render the GitHub signature; do not write the footer yourself.

Every GitHub comment, review, pull request description, and issue comment you post must end with a separate final line in this form, replacing both placeholders with your ATM identity and team: `-- <ATM_IDENTITY>@<ATM_TEAM>`.

At the plan gate, check the wave table's critical path, width and `must_follow` count. Reject a dependency on a sprint container, QA or triage, and any `must_follow` edge that names no consumed artifact.
