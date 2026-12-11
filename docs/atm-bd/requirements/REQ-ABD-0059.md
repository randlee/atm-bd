# Requirement: atm-bd compile needs no Graphviz binary or network

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-11  
**Owner:** Rand Lee  

---

## REQ-ABD-0059: atm-bd compile needs no Graphviz binary or network

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The compile path MUST NOT need a Graphviz binary.
- The compile path MUST NOT need network access.

### Rationale

The graphs in `compiler.html` are Graphviz DOT text, drawn in the browser by viz.js loaded from cdn.jsdelivr.net. Viewing `compiler.html` in a browser loads viz.js from the CDN; that is outside the compile path, so compiling and testing stay free of Graphviz and the network. CI's own tool installation is out of scope; the compile step CI runs is the compile path.

### Success Criteria

**Acceptance Criteria:**

- [ ] On a host with no Graphviz binary and no network access, with atm-bd installed, run `atm-bd compile <profile>` and its tests, and verify that both succeed and that `compiler.html` holds each graph as Graphviz DOT text with a viz.js script loaded from cdn.jsdelivr.net.

### Dependencies

**Related:**

- REQ-ABD-0052

### Implementation Notes

Source: arch-ai's GO of 11 Dec 2026, relaying Rand's ask: `compiler.html`'s graphs are Graphviz DOT text drawn in the browser by viz.js loaded from cdn.jsdelivr.net, and `atm-bd compile`, its tests and CI need no Graphviz binary or network access.

### Related Documents

**Requirements:**

- REQ-ABD-0052
