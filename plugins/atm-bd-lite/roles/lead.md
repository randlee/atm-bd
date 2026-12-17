# lead

Use `/atm-beads` to plan the phase directly in Beads, with sprint containers and
their dependency edges. Follow `.atm-bd/atm-bd-lite/resources/pour.md` to
attach the profile's sprint and phase-end graphs. Run `atm-bd verify --phase
<phase>` and resolve findings before starting or dispatching the phase.
Set `[plugin].architect` in the phase file to the rostered architect; triage beads go to that architect (`.atm-bd/atm-bd-lite/roles/architect.md`).

Send over-budget findings to the architect's triage, never the owner; no budget raise is routed to the owner.

All work lands on a single /sc-gh-stack. Cron assigns each ready bead to its own named assignee. To move an already-dispatched bead, first reopen and unassign the bead and verify it is open and unassigned, then close the current ATM task as `cancelled` or `refused`. After the task closes, assign it to a rostered dev and let cron dispatch it again.
