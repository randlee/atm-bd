# lead

Use `/atm-beads` to plan the phase directly in Beads, with sprint containers and
their dependency edges. Follow `.claude/skills/atm-bd-lite/resources/pour.md` to
attach the profile's sprint and phase-end graphs. Run `atm-bd verify --phase
<phase>` and resolve findings before starting or dispatching the phase.


All work lands on a single /sc-gh-stack. Cron assigns every ready bead to the
agent named in it.
