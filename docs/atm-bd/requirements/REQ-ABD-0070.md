# Requirement: Keep installed formulas, templates, and references in one tracked profile-owned set

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0070: Keep installed formulas, templates, and references in one tracked profile-owned set

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each formula or template file that only one profile provides MUST be stored beneath that profile's `.atm-bd/<profile>/` directory, with formulas under `formulas/` and templates under `templates/`.
- Each role file and skill reference file a profile provides MUST be stored beneath a directory named for its owning profile or profile-base under `.atm-bd/`.
- A repository MUST contain only one set of a profile's formula and template files, not one set per harness folder.
- Formula and template files that install writes under `.atm-bd/` MUST be tracked by Git in the repository.
### Rationale

This record sets the repository layout for formulas, templates, and skill reference files while keeping those files in one repository set. Source anchors: ANC-025, ANC-056, ANC-065, ANC-079, ANC-121, ANC-124.

### Success Criteria

- A profile-only formula file is at `.atm-bd/<profile>/formulas/` and a profile-only template file is at `.atm-bd/<profile>/templates/`.
- Profile role and skill reference files are under their owning profile or profile-base directory beneath `.atm-bd/`.
- Formula and template files are present as one set rather than repeated in harness folders.
- Formula and template files written under `.atm-bd/` are tracked by Git.
