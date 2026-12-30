---
id: philosophy/knowledge-free-labor-expensive
title: Knowledge Is Free, Labor Is Expensive (Sustainability & Maintainer Energy)
type: philosophy
audience: [user, developer, ai]
repos: [freemocap]
provenance: website-policy
status: active
tags: [soul/philosophy, era/v2-2025-2026, status/active]
summary: Anything that can be infinitely and losslessly duplicated (code, docs, videos) is always free; labor, hardware, and cloud costs money — and maintainer energy is the primary scarce resource to protect.
derived_from:
  - "[[2026-state-of-the-skelly]]"
sources:
  - kind: website
    title: "freemocap.org — Services Policy"
    url: "https://freemocap.org/services.html"
  - kind: youtube
    title: "2026 State of the Skelly Address"
    url: "https://www.youtube.com/watch?v=VJrwao11HwA"
    timestamp: "00:10:34"
---

# Knowledge Is Free, Labor Is Expensive

FreeMoCap operates on a clear, principled sustainability boundary stated on `freemocap.org/services`:

- **Always Free:** Anything that can be infinitely and losslessly duplicated — source code, documentation, tutorials, videos, and educational materials. No subscription walls, no per-minute processing tokens, no paywalled core features.
- **Paid (when needed):** Anything that cannot be infinitely and losslessly duplicated — dedicated human labor (custom setup, training, analysis pipelines, dedicated support), cloud compute, and physical equipment (cameras, cables, rigid ChArUco boards).

## Protecting Maintainer Energy

Inspired by Nadia Eghbal's *Working in Public*, FreeMoCap treats **maintainer energy** as the scarcest resource in open source. Maintainer burnout kills more projects than technical defects.

This directly shapes engineering and community decisions:
- Prefer **clean repo boundaries** (`skellycam`, `skellytracker`, `skellyforge`, `freemocap`) so contributors and AI agents can work on one component without breaking the rest.
- Prefer **simple, self-describing protocols and contracts** over clever stateful optimizations that create subtle support nightmares.
- Invest in **diagnostics, documentation, and AI-accessible institutional memory** (`freemocap-mcp`) so common setup, calibration, and contributor questions are answered accurately without draining core maintainers.
