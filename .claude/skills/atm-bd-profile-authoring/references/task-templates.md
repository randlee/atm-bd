---
name: task-templates
anchors: [ANC-056, ANC-122, ANC-123, ANC-136, ANC-137, ANC-138]
author: "profile author"
reader: "sc-compose and atm task assign"
extension: "add a template to a profile or its declared base"
facts:
  ANC-056: "atm-bd install must write each template file that only one profile provides to .atm-bd/<profile>/templates/ in the repository."
  ANC-122: "A profile's skill or agent files must call sc-compose with a template path relative to the repository root that names a template file in the repository."
  ANC-123: "A profile's skill or agent files must call atm task assign with a template path relative to the repository root that names a template file in the repository."
  ANC-136: "Once sc-compose 1.10 is released, profile templates that sc-compose renders must be referenced from the installed package through an sc-compose drop-in instead of being copied into the repository."
  ANC-137: "When atm-bd install installs or upgrades a profile, it must register the installed package's template folders with sc-compose through a drop-in, so those templates need no copy in the repository."
  ANC-138: "When a repository contains a template with the same name as a template in the installed package, sc-compose must use the repository's template."
---

# Task templates

Task templates provide assignment text to the task and template renderers. The front matter is the authority for the placement, reader and extension facts for this class.
