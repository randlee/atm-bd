---
name: atm-bd-profile-authoring
description: Author atm-bd profiles and repository extensions; consult the class reference for what each file is, who reads it, where it lives and how it is extended.
---

# Profile authoring

Use this reference when authoring a profile or adding repository-specific content. It describes each class of file, its reader, placement and extension mechanism. This skill is for this repository and is not shipped or installed into consumer repositories.

**RULE 1 — One fact, one place.** Each class has exactly one reference file. Its front matter is the only place that class's facts—paths, layers, readers and extension points—are written; elsewhere, link to the reference instead of restating them.

**RULE 2 — Profiles override; silence opts in.** "if a profile has an additional item to check or opt out of, they should be able to do so. if they do nothing, they opt-in to atm-bd default." (Rand, 15 Dec). Every subcommand must run through a `CoreProfile` method a profile may override; those that do not yet: atm-bd#434.

| Class | Reference |
| --- | --- |
| Role | [references/role.md](references/role.md) |
| Formulas | [references/formulas.md](references/formulas.md) |
| Task templates | [references/task-templates.md](references/task-templates.md) |
| Skills and subagents | [references/skills-and-subagents.md](references/skills-and-subagents.md) |
| References | [references/references.md](references/references.md) |
| Hook and cron scripts | [references/scripts.md](references/scripts.md) |
| Settings | [references/settings.md](references/settings.md) |
| Profile bases | [references/profile-bases.md](references/profile-bases.md) |
| Quality policy | [references/quality-policy.md](references/quality-policy.md) |

For the shared hook doctor protocol, see [hook authoring](references/hook-authoring.md).
