# Intent - atm-bd shared tool

Written 2026-11-30 by arch-ai. **Approved:** Rand, 2026-11-30 21:00 PT: "atm-bd intent is fine for now" (via arch-ai).

## What this plan is for

The atm-bd repository holds the one shared tool (`queues`, `cron`, `console`, `verify`) and the shared types that every orchestration profile runs on: atm-bd-lite here, hexide-lite and hexide-swarm in hexide-bd. It exists because the same job in atm-bd-orchestration grew a close hook of more than 1,000 lines.

## What success looks like

- A profile is a few hundred lines of hooks and cron in total.
- The tool keeps no state of its own and reads what it needs from beads and ATM.
- A phase file's `profile` line is the only switch.
- Every behaviour has a record before it has code.

## What is deliberately out of scope

- Copying atm-bd-orchestration's queues, cron or console before an architecture review.
- Redesigning atm-bd-orchestration itself.

## Anchors

Anchors for this plan live in `anchors.json` (record of truth) and are rendered to `anchors.md`. Requirements and ADRs that govern this plan are listed there too, under their own IDs.
