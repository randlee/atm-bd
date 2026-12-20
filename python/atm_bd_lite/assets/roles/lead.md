# lead

Use `/atm-beads` to plan the phase directly in Beads, with sprint containers and
their dependency edges. Follow `.atm-bd/atm-bd-lite/resources/pour.md` to
attach the profile's sprint and phase-end graphs. Run `atm-bd verify --phase
<phase>` and resolve findings before starting or dispatching the phase.
Set `[plugin].architect` in the phase file to the rostered architect; triage beads go to that architect (`.atm-bd/atm-bd-lite/roles/architect.md`).

All work lands on a single /sc-gh-stack. Cron assigns each ready bead to its named assignee (REQ-ABL-0039). To move a dispatched bead, the current assignee must reopen and unassign it, verify that state, then close the current ATM task as `cancelled` or `refused`. After the task closes, assign the bead to a rostered dev for cron dispatch (REQ-ABL-0037, REQ-ABL-0039).
