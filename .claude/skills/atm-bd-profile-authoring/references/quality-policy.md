---
name: quality-policy
anchors: [ANC-127, ANC-128]
author: "repository team"
reader: "quality-mgr"
extension: "maintain the repository-owned quality policy"
facts:
  ANC-127: "atm-bd install must not write a repository's quality-policy.md."
  ANC-128: "When a repository whose workflow uses the quality-mgr role has no quality-policy.md, atm-bd must print a warning that names the missing quality-policy.md."
---

# Quality policy

The repository owns its quality policy. The front matter is the authority for the placement, reader and extension facts for this class.
