---
id: invariant/stable-client-controls
title: Stable Client Controls and Independent Server/Client Recovery
type: invariant
audience: [developer, ai]
repos: [freemocap]
provenance: canonical
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
summary: A remembered client error must never disable a control, rename an action to Retry, or block fresh recovery after a failure, server restart, or reconnect.
governs:
  - repo/freemocap
  - build/frontend
justified_by:
  - "[[mission-and-open-science]]"
  - "[[knowledge-free-labor-expensive]]"
sources:
  - kind: repo-rule
    title: "FreeMoCap AGENTS.md — Client recovery and stable controls"
---

# Invariant: Stable Client Controls & Independent Recovery

## Rule

Server and Electron/React client processes can fail or restart independently. A remembered client error must **never** block recovery or become a prerequisite for the next user action.

1. **Keep action labels stable:** e.g. `"Real-time processing"` stays `"Real-time processing"` before, during, and after failure. Never substitute `"Retry"` or silently replay a stale failed request.
2. **Errors are diagnostics only:** never disable a button, refuse a fresh request with current settings, or resurrect stale state because an earlier attempt failed.
3. **Derive active/inactive UI state strictly from current server observations:** new full snapshots supersede old state, and late responses from obsolete connections are ignored.
4. **Recovery without page refresh:** server restart and reconnect must work cleanly against the visible control path without telling the user to reload or restart the whole app.
