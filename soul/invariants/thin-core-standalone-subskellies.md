---
id: invariant/thin-core-standalone-subskellies
title: Thin Core and Standalone Sub-Skellies
type: invariant
audience: [developer, ai]
repos: [freemocap, skellycam, skellytracker, skellyforge, skellyblender, skellylogs, skellypings]
provenance: canonical
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
summary: skellycam, skellytracker, and skellyforge must remain independently usable and must never import one another or Core; Core owns multi-repo composition only.
governs:
  - repo/freemocap
  - repo/skellycam
  - repo/skellytracker
  - repo/skellyforge
  - build/architecture
  - build/repo-directory
justified_by:
  - "[[knowledge-free-labor-expensive]]"
  - "[[mission-and-open-science]]"
sources:
  - kind: repo-rule
    title: "FreeMoCap Polyrepo AGENTS.md — Thin Core and standalone sub-skellies"
---

# Invariant: Thin Core and Standalone Sub-Skellies

## Rule

1. **`skellycam`, `skellytracker`, and `skellyforge` must remain independently usable.** They must **never** import one another or `freemocap` Core — including in tests or type-only `TYPE_CHECKING` imports.
2. **Keep Core (`freemocap`) thin.** Code belongs in `freemocap` only when it inherently coordinates multiple subrepositories (pipeline composition, adapters, transport, Electron/React UI, cross-repo integration tests). Single-component logic, schemas, detector recipes, geometry math, and unit tests belong in the owning sub-skelly.
3. **Never bypass package boundaries** with sibling-path hacks or `PYTHONPATH` manipulation; use normal editable package imports declared in `pyproject.toml`.

## Why Contributors and AI Agents Often Violate This

AI coding assistants frequently try to "help" by adding a quick helper in Core that re-implements detector keypoint rules (which belong in `skellytracker`) or imports `skellyforge` geometry types inside `skellytracker`. That collapses the v2 refactor right back into v1's monolithic coupling, breaks standalone usability for external researchers, and increases maintenance burden.

## Vocabulary Check

- **Keypoint:** raw 2D detector output (`skellytracker`).
- **Mapping:** rules converting detector keypoints into named anatomical landmark observations (owned and evaluated by `skellytracker`).
- **Landmark:** anatomical model point in a segment's local frame (`skellyforge`).
