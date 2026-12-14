---
name: settings
anchors: [ANC-013, ANC-085, ANC-091, ANC-092, ANC-093, ANC-094, ANC-095, ANC-105, ANC-125, ANC-129, ANC-130, ANC-131, ANC-132, ANC-133, ANC-134, ANC-141]
author: "profile author supplies package defaults; repository team supplies overrides"
reader: "atm-bd and the profile"
extension: "repository settings and local overrides follow the front-matter facts"
facts:
  ANC-013: "A phase file must select its orchestration with a line of the form `profile = \"<name>\"`, for example `profile = \"hexide-lite\"` or `profile = \"hexide-swarm\"`."
  ANC-085: "The [provider] settings (the GitHub commands) must be set once per repository, not in each phase file."
  ANC-091: "Repository overrides of profile settings must not work by atm-bd install merging hand edits of an installed profile file back into that file on reinstall."
  ANC-092: "When atm-bd install upgrades a profile in a repository, it must check which of that profile's settings the repository overrides and list each overridden setting in its output."
  ANC-093: "atm-bd must construct a profile from the class named by the repository setting implementation = \"<module>:<Class>\" in .atm-bd/<profile>/<profile>.toml when that setting is present, instead of the class from the installed package's entry point."
  ANC-094: "The module named by a repository implementation setting may be a file committed in the repository under .atm-bd/<profile>/, and atm-bd must be able to import it from there."
  ANC-095: "When atm-bd install upgrades a profile in a repository that sets implementation for that profile, it must report the implementation setting as an override."
  ANC-105: "atm-bd install must list the settings that '.local.' files in the repository override."
  ANC-125: "atm-bd install must not touch any '.local.' file: it must not write, overwrite or delete a file whose name contains '.local.'."
  ANC-129: "Phase files .atm-bd/phase-<p>.toml must be tracked by git in the repository."
  ANC-130: ".atm-bd/installed.toml must be tracked by git in the repository."
  ANC-131: "Profile definition settings (stages, hooks, templates, cron, close_types, roles, policy params) must come from the profile's package as defaults that a repository can override in .atm-bd/<profile>/<profile>.toml."
  ANC-132: "atm-bd must read team settings (default_team, identity, welcome message, roster max_tasks) from .atm.toml and the ATM roster and must not store them in its own files."
  ANC-133: "atm-bd must take ATM_IDENTITY, ATM_TEAM and the task scratch and worktree paths only from the process environment and must not store them in any file."
  ANC-134: "The phase cron schedule must be a setting with a global default value, not a value fixed in code."
  ANC-141: "The atm-bd timeouts for ATM commands, phase start and stop, and subprocess calls must be settings with global default values, not values fixed in code."
---

# Settings

Settings let a repository select and configure the profile used by a phase. The front matter is the authority for the placement, reader and extension facts for this class.

ANC-135 was superseded by G7: per-version environments under `~/.local/share/atm-bd/venvs/` remain machine-local and outside Git (Rand approval, arch-ai message `01M9SE6VS02M9Z3TGGH8YSZVDX`).
