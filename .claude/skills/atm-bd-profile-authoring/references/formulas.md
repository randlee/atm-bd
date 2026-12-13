---
name: formulas
anchors: [ANC-025, ANC-065, ANC-139, ANC-140]
author: "profile author"
reader: "bd formula pour; sc-compose when a template requires rendering"
extension: "add a formula to a profile or its declared base"
facts:
  ANC-065: "atm-bd install must write each formula file that only one profile provides to .atm-bd/<profile>/formulas/ in the repository."
  ANC-139: "Formula and template files that are rendered by the sc-compose CLI or the sc-compose Python package may be referenced from the installed profile package instead of a repository copy."
  ANC-140: "atm-bd install must keep writing repository copies of formula and template files until sc-compose's drop-in support has been tested after its release."
---

# Formulas

Profile formula files describe the work a profile can pour. For installed or read file placement, follow `owned_file_placement` in the role reference; this front matter is the authority for formula-specific reader and extension facts.
