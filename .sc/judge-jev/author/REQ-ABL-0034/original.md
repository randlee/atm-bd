# Requirement: Lite hooks use supported ATM actions and templates

**Status:** Draft
**Version:** 0.1.0
**Created:** 2026-12-08
**Last Updated:** 2026-12-08
**Owner:** Rand Lee

## REQ-ABL-0034: Lite hooks use supported ATM actions and templates

### Requirement Statement

**MUST statements:**

- A Lite hook that dispatches a task assignment MUST return a \`task.assign\` ATM action in its handled reply.
- The assignment action MUST carry the existing stage template and its variables as a \`Template\` message source.
- Lite assignment actions MUST use \`dev_template\` for dev and fix, \`qa_template\` for QA, and \`land_template\` for land.
- A Lite task-close hook MUST read close evidence from \`message_source.Template.var_file_values\` when the close uses \`--template --vars\`.
- A Lite task assignment template MUST ask the agent to close with \`atm task close <bead> <outcome> --template <template>.j2 --vars <json>\`.
- Lite MUST use existing templates for assignment, close, and reports; it MUST NOT add a template for a message type that has no existing template.
- A Lite reply that needs a message type with no existing template MUST report the uncovered message type in the change review.

### Rationale

ATM owns command execution from hook replies. Returning an ATM action preserves the normal template admission and request validation path. Template close variables are the typed report input for the close hook.

### Success Criteria

- [ ] Each Lite assignment stage returns the mapped template source in a \`task.assign\` action.
- [ ] A \`task.close\` request using \`Template.var_file_values\` supplies typed dev, QA, and land evidence to the hook.
- [ ] Each Lite assignment template uses a template based close command with JSON variables.
- [ ] Every reported message type maps to an existing template, or is listed as an uncovered type in the change review.

### Related Documents

- REQ-ABL-0029
- REQ-ABL-0033
- REQ-ABD-0040
