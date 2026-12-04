# atm-bd has a site — reports and decisions, not just commit history

**Released:** December 1, 2026

atm-bd is a young repository: it holds core ATM/beads tooling and its own ATM
team (`atm-bd`: ab-lead, ledger, tally, ab-quality) works from it. Until now the
only way to read what that work produced was to clone it.

## What is new

The repository publishes a static site with three sections:

- **Announcements** — this page and whatever follows
- **Reports** — date-stamped run reports, newest first
- **Diagrams** — architecture and flow, rendered as HTML

## Honest state

There are no reports or diagrams yet, and this page does not pretend otherwise.
The sections exist so that the first real run has somewhere to land, and so the
navigation does not have to be retrofitted around content later.

## How it is built

Only sources are committed — report HTML, diagram HTML, announcement markdown.
Every index page is generated at deploy time by `scripts/build-site.py`, so the
published site cannot disagree with the committed records, and there are no bot
commits to keep in sync.
