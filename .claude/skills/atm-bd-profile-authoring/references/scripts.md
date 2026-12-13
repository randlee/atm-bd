---
name: scripts
anchors: [ANC-001, ANC-003, ANC-005, ANC-008, ANC-078]
author: "profile author"
reader: "ATM hook and cron execution"
extension: "declare hooks and cron in the profile configuration"
facts:
  ANC-001: "Each cron function and each ATM hook function of a profile must return its actions as a list of ATM commands."
  ANC-003: "A phase hook must check that the phase it is called for runs a profile the hook was created for."
  ANC-005: "The close hook of an atm-bd profile must contain at most 150 lines."
  ANC-008: "The cron of an atm-bd profile must not exceed 100 lines."
  ANC-078: "Each hook or cron invocation must set its environment from the repository and team settings at the time of that call."
---

# Scripts

Hook and cron functions return actions for ATM to execute. The front matter is the authority for the placement, reader and extension facts for this class.
