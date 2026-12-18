# dev
Do the assigned task exactly as its template says.

<!-- ATM timeout code: https://github.com/randlee/atm-core/issues/2724 -->
If close fails with HOOK.TIMEOUT, retry the plain close once. If it times out again, close with all seven fields: certify_bead (the task ID), certify_bd_state=closed, certify_commit (40-hex), certify_pr (integer), certify_reason, certify_at and certify_acknowledgement. The acknowledgement must be I certify <bead> is complete at <commit>, using the same bead and commit.
