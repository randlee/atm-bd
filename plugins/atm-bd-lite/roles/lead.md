# lead

Use `/atm-beads` to plan the phase directly in Beads, with sprint containers and
their dependency edges. Follow `.claude/skills/atm-bd-lite/resources/pour.md` to
attach the profile's sprint and phase-end graphs. Run `atm-bd verify --phase
<phase>` and resolve findings before starting or dispatching the phase.

All work lands on a single /sc-gh-stack. Cron assigns each ready bead to its own named assignee. To move an already-dispatched bead, return/cancel its current ATM task, set the bead open and assign it to a rostered dev, then let cron dispatch it again.

Run the profile plan gate in `.claude/skills/atm-bd-lite/resources/plan-gate.md` after plan hardening.
