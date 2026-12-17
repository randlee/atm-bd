# Phase d intent

Goal (Rand 16-17 Dec): Pydantic is the one validation layer; atm-bd owns one hook router that matches (hook, type), validates with the row's Pydantic model and calls the row's script ("zero duplicate code"); each profile owns only its [[routes]] table, models and scripts. Bead ids carry the phase. Release 0.25.38.

Design: ~/.config/atm/share/atm-bd/phase-d-hook-router-design.md, signed off by Rand 17 Dec for sections 1-6, 8 (8a-8d) and 10. Edge cases E1 (template phase differs from bead id phase) and E2 (untyped refusal false blocks) are studied in a later phase; no extra refusals now.

The sprints, budget (+18 frozen ceiling), waves and decisions are in the beads: plans/phase-d/phase-d.beads.jsonl (root abd-phase-d).
