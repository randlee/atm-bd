---
name: references
anchors: [ANC-079]
author: "profile or base author"
reader: "the skill that links to the reference"
extension: "add supporting reference material to the supplying profile or base"
facts:
  ANC-079: "atm-bd install must consolidate each skill's reference files in the repository under .atm-bd/<profile>/ or .atm-bd/<profile-base>/."
---

# References

Reference files hold supporting material for profile skills. The front matter is the authority for the placement, reader and extension facts for this class.

For the shared hook doctor protocol, see [hook authoring](hook-authoring.md).

Use `<harness>` for the harness folder containing the referencing file (`.claude`, `.codex`, or `.cursor`), and `<profile>` for each installed profile. For example, `<harness>/skills/x/SKILL.md` resolves within that harness, and `.atm-bd/<profile>/resources/pour.md` resolves once per installed profile. Lint checks every expansion and reports missing paths. Each profile installing the atm-beads skill must provide `resources/pour.md` in its wheel.
