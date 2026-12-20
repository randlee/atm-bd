# Phase j (hotfix): CODEOWNERS rows and the queues reminder cron

Request (Rand 2026-12-20, relayed by ab-lead 01MA98068SMJ8FEW95JM31JF80): two approved items in two parallel sprints, and nothing else.
- j-1, F7 / abd-phase-g.12: CODEOWNERS rows that match no file. Rand's retargets and deletions are listed below.
- j-2: Rand: "Yes - add queues reminder cron". Every 15 minutes, send the phase lead one message, "run atm-bd queues --phase <x>". No other logic and no bd reads. It lives in the shared base, so every profile inherits it.

Base: develop beee2f6c (0.26.0).
