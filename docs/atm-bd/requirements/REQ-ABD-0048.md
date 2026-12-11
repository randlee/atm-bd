# Requirement: Compiler template rendering

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0048: Compiler template rendering

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST render every `*.j2` template it reads with `sc-compose`, using values from that template's `examples` header.
- `atm-bd compile <profile>` MUST read an `examples` header from the template header's `metadata.examples` key, as a mapping from value-set name to a mapping of template variable names to values.

### Rationale

Render values travel with each template, so the compiler needs no other source of values. The rule covers every Jinja template the compiler reads, not only formula templates. Example header:

```yaml
metadata:
  examples:
    default: {parent: abd-1, ref: s1}
    with_fixes: {parent: abd-1, ref: s1, fixes: true}
```

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a profile with a `*.formula.toml.j2` template and another `*.j2` template, each with an `examples` header, verify that the compiler renders both with `sc-compose` using those values.
- [ ] Given the example header above, verify that the compiler reads two value sets, `default` and `with_fixes`, each with its variable values.

### Dependencies

**Related:**

- REQ-ABD-0040
- REQ-ABD-0056
- REQ-ABD-0057

### Implementation Notes

Source: Rand's rulings D-CMP-1 (render values live in each j2 template front-matter header, key `examples`) and D-CMP-5 (every `*.j2` template the compiler reads, not only `*.formula.toml.j2`); `examples` shape proposed by ab-lead. Earlier source: bead `abd-l7i`, input (4). Rand's ruling of 2026-12-10 16:26 moves `examples` under `metadata:` in every template header (`metadata: { examples: { <set>: { variable: value } } }`).

### Related Documents

**Requirements:**

- REQ-ABD-0040
- REQ-ABD-0056
- REQ-ABD-0057
