| Candidate | Pairs / requests | Skips | Flagged comparison leads reviewed | Result |
| --- | ---: | ---: | --- | --- |
| ADR-ABD-0006 | 329 / 42 | 0 | REQ-ABD-0024, REQ-ABD-0025, REQ-ABD-0025, REQ-ABD-0036, REQ-ABD-0073 | Complete; no unresolved findings |
| ADR-ABD-0008 | 329 / 42 | 0 | REQ-ABD-0065 | Complete; no unresolved findings |
| REQ-ABD-0026 | 329 / 42 | 0 | REQ-ABD-0074 | Complete; no unresolved findings |
| REQ-ABD-0045 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0046 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0058 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0069 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0070 | 326 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0071 | 327 / 42 | 0 | REQ-ABD-0065, REQ-ABD-0070 | Complete; no unresolved findings |
| REQ-ABD-0072 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0073 | 327 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0074 | 328 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0075 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0076 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0077 | 326 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0078 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0079 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |
| REQ-ABD-0080 | 329 / 42 | 0 | None above review threshold | Complete; no unresolved findings |

Resolved findings:

- `REQ-ABD-0073` vs `REQ-ABD-0026` / `ADR-ABD-0006`: Rand ruled warn and keep edited installed files, replacing only with `--force`; the legacy records now limit refresh to unedited files and link 0073.
- `REQ-ABD-0074` vs `REQ-ABD-0026` / `ADR-ABD-0006`: the protected `.local.` and `quality-policy.md` paths are outside the install-owned refresh set.
- `REQ-ABD-0071` vs `REQ-ABD-0065` / `REQ-ABD-0070`: package resource support is compatible with repository-root-relative template paths and one profile-owned source set.
- `ADR-ABD-0008` vs `REQ-ABD-0065` / `REQ-ABD-0070`: package resolution and the repository profile-base have distinct scope; 0070 is a compatible install refinement.
- `REQ-ABD-0073` vs `REQ-ABD-0058`: 0058 marks old path/overwrite acceptance text historical; checksum tracking is compatible.
- `REQ-ABD-0071` / `REQ-ABD-0068`: removed duplicate ANC-123 duty from 0071; 0068 remains the owner.
