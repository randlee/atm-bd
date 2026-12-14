# rp-1 dev-gate reproduction inputs

These files preserve the exact inputs recorded by `dev-20261214T040019Z-abd-rp-1.group-dev`:

- `item.txt`: 4,275 Unicode characters, SHA-256 `4f696b378b8c5bc252b31c252489c5f34112005515680ee1fbe76e37eb683e97`.
- `anchors.json`: SHA-256 `d911e8e24e7c00069ebf068861465ff796b41ec98dcbbddd334e12200b199eef`; this is byte-identical to the run's `docs/plans/atm-bd-shared-tool/anchors.json`.
- `overrides.json`: the ANC-149 dev question override used in the run, SHA-256 `582611a67f484a3ae21aeb2d571ccd2df75cca761c15dd2e094d1f211df6a660`.

The original run used item id `abd-rp-1.group-dev`, title `rp-1: delete the duplicate core phase report; records`, and anchors in this order: ANC-149, ANC-148. ANC-148 was excluded by its recorded N/A ruling. The original run passed ANC-149 at confidence 0.88.

From the repository root, rerun with:

```sh
SC_PROJECT=atm-bd python3 .codex/skills/plan-anchoring/scripts/jev_judge.py judge \
  --anchors docs/plans/atm-bd-shared-tool/anchor-runs/abd-rp-1-gate-reproduction/anchors.json \
  --gate dev \
  --item-id abd-rp-1.group-dev \
  --item-title 'rp-1: delete the duplicate core phase report; records' \
  --item-file docs/plans/atm-bd-shared-tool/anchor-runs/abd-rp-1-gate-reproduction/item.txt \
  --anchor ANC-149 \
  --anchor ANC-148 \
  --overrides-file docs/plans/atm-bd-shared-tool/anchor-runs/abd-rp-1-gate-reproduction/overrides.json \
  --run-dir docs/plans/atm-bd-shared-tool/anchor-runs
```
