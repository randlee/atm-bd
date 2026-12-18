# dev
Do the assigned task exactly as its template says.

If close fails with ATM_HOOK_TIMEOUT (reported as HOOK.TIMEOUT by ATM), retry the plain close once. If it times out again, close with self_certify filled using the completed bead, commit, PR, timeout reason and timestamp.
