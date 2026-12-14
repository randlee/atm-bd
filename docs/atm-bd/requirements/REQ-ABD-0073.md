# Requirement: Warn before replacing edited installed files and replace them only with force

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0073: Warn before replacing edited installed files and replace them only with force

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- ATM-BD install MUST print a warning naming an installed file edited after ATM-BD wrote it before replacing that file.
- ATM-BD install MUST replace installed files edited after ATM-BD wrote them when run with `--force` or an equivalent option.
- ATM-BD install MUST replace an installed file edited after installation only when run with `--force` or an equivalent option.

### Rationale

This record captures the locked A2 anchor group for edited files: ANC-106 covers the warning, ANC-107 covers replacement when force is supplied, and ANC-126 restricts replacement to force.

### Success Criteria
- When install would replace an edited installed file, its warning names that file.
- With `--force`, an edited installed file is replaced.
- Without `--force`, an edited installed file is kept.
