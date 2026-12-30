---
id: invariant/self-describing-transport
title: Fully Self-Describing Transport Messages
type: invariant
audience: [developer, ai]
repos: [freemocap]
provenance: canonical
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
summary: Every server-to-client transport message carries everything needed to interpret it independently without relying on prior server/client schema state.
governs:
  - repo/freemocap
  - build/backend
  - build/frontend
justified_by:
  - "[[knowledge-free-labor-expensive]]"
derived_from:
  - "[[2026-10-15-dev-update]]"
sources:
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:09:54"
  - kind: repo-rule
    title: "FreeMoCap AGENTS.md — Self-describing transport"
---

# Invariant: Fully Self-Describing Transport Messages

## Rule

**Transport is deliberately fully self-describing.** Every WebSocket/CBOR message from the FreeMoCap backend carries all metadata needed to interpret it independently, without matching prior server/client handshake or schema state.

- **Do not propose** delta-only metadata, schema-then-samples stateful decoding, or stripping repeated wire metadata during unrelated refactors.
- Before claiming transport/visualization overhead, trace the full path end-to-end: encoding, connection-owned decoder caches/reconciliation, static-model subscriptions, and worker buffer reuse.

## Why This Tradeoff Is Intentional

As Jon explains in `kkj2Ba7TcHY @ 00:09:54`, earlier "schema-then-samples" protocols (like Lab Streaming Layer) risk silent desynchronization whenever a client reconnects, reloads, or misses an earlier packet. Sending repeated metadata per frame is an accepted, measured tradeoff so a freshly connected or reconnected client can render any frame immediately and never desync.
