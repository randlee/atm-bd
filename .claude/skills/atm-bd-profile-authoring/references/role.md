---
name: role
purpose: Session-start guidance for a team job.
requirements: [REQ-ABD-0043, REQ-ABD-0044, REQ-ABD-0045, REQ-ABD-0046, REQ-ABD-0058]
anchors: [ANC-019, ANC-021, ANC-025, ANC-061, ANC-062, ANC-063, ANC-064, ANC-066, ANC-146]
owned_file_placement: "Every installed or read role and formula file sits under a path naming its owning profile, or its profile-base for shared files (ANC-025, ANC-146)."
role_file_copies: "Exactly one copy of each role file exists, at .atm-bd/<profile>/roles/<file>, or .atm-bd/<profile-base>/roles/<file> for a shared role (ANC-146)."
repository_role_selection: ".atm/roles/<role>.md is included for an agent with that role whenever it exists, whether or not any phase is in progress (ANC-061, ANC-064); .atm/roles/<profile>/<role>.md only while a phase of that profile is in progress."
identity:
  source: ATM roster
  selectors: [ATM_TEAM, ATM_IDENTITY]
  phase_selection: in-progress phases for the selected team
  phase_roles: roster role, plus phase-lead when the phase names the identity as lead
layers:
  - id: base-directive
    source: ".<harness>/agents/<agent>.md"
    output_line: "Read .<harness>/agents/<agent>.md for your directive"
    selection: roster role, with qa mapped to quality-mgr
    label: harness
    reader: atm-bd instructions via the session-start hook
  - id: profile-role
    registration: "installed profile assets/roles.toml [roles]"
    source: [".atm-bd/<profile>/roles/<file>", ".atm-bd/<profile-base>/roles/<file> for shared roles"]
    writer: atm-bd install
    storage: installer-managed; see owned_file_placement
    git: per repository policy for installed files
    selection: matching role registered by each in-progress phase's profile
    label: profile
    output_line: "<profile> active on phase <phase>; read <absolute path>"
    extension: profile author adds the role file and registers it
  - id: repo-profile
    source: ".atm/roles/<profile>/<role>.md"
    writer: repository team
    git: committed
    selection: see repository_role_selection
    label: profile
    extension: repository team adds role text for the profile
  - id: repo-global
    source: ".atm/roles/<role>.md"
    writer: repository team
    git: committed
    selection: see repository_role_selection
    label: repo
    extension: repository team adds role text for any roster role
output:
  command: "atm-bd instructions --harness <harness>"
  session_line: "session=<session id> team=<ATM team> identity=<identity>"
  order: [session, base-directive, profile-role, repo-profile, repo-global]
  dedupe: a file selected by multiple in-progress phases is listed once with every selecting profile and phase
  sample_deduplicated_output_line: "read <absolute path> once for <profile> on phase <phase> and <profile> on phase <phase>"
  role_content: include selected role files' text; identical across claude, codex, and cursor
  repo_additions: never overwritten by atm-bd install
  missing_roster_role: exactly one stderr line, no role instruction, and exit status 0
---

# Role

A role is the guidance a person writing a profile provides for a team job. The front matter defines the sources, selection, placement, readers and output order; it is the authority for those facts.

To add a role, follow the `profile-role` registration and extension entries. To supplement guidance in one repository, follow the applicable `repo-profile` or `repo-global` entry; these entries also cover roles that a profile does not define. The `output` entries describe what the session-start reader emits and how repeated selections are combined.

For installed or read file placement, follow `owned_file_placement` and `role_file_copies`. For repository role inclusion and phase selection, follow `repository_role_selection`.

The requirements named in the front matter govern this class. Their acceptance tests remain in the respective records; when implementation differs from the superseding placement, use the front matter as the design authority for the follow-up work.
