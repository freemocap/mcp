---
id: invariant/dense-arrays-and-reference-data
title: Dense Vectorized Hot Paths and Reference-Recording-First Testing
type: invariant
audience: [developer, ai]
repos: [freemocap, skellytracker, skellyforge]
provenance: canonical
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
summary: Keep numerical frame paths in dense arrays with prepared indices (never per-keypoint dicts or scalar frame loops), and test against freemocap_test_data / freemocap_sample_data first.
governs:
  - repo/freemocap
  - repo/skellytracker
  - repo/skellyforge
  - build/testing
  - build/pipeline
justified_by:
  - "[[mission-and-open-science]]"
derived_from:
  - "[[2026-10-15-dev-update]]"
sources:
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:03:50"
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:14:50"
  - kind: repo-rule
    title: "FreeMoCap AGENTS.md — Test data and performance"
---

# Invariant: Dense Arrays & Reference-Recording-First Testing

## Numerical Performance Rule

Keep numerical frame paths in **dense arrays with prepared indices**. Do not introduce per-keypoint Python dictionaries or scalar per-frame Python loops on hot paths — a classic AI-generated performance regression that makes posthoc processing and calibration orders of magnitude slower (`kkj2Ba7TcHY @ 00:14:50`).

## Reference Recordings Rule

**Use the canonical reference recordings first for every test, timing benchmark, and bug reproduction** (`~/freemocap_data/recordings/`):

| Recording | Frames per camera | Purpose |
| --- | --- | --- |
| `freemocap_test_data` | 222 at 6 fps | Fast structural & pipeline checks |
| `freemocap_sample_data` | 1,108 at 30 fps | Live speed, filtering, full acceptance runs |

- Both capture the same 3-camera (720×1280) session with a 7×5 ChArUco board (58 mm squares) followed by a moving person.
- Never demand live cameras unless testing camera hardware capture itself (`skellycam`). Use `MockCameraGroup` to replay reference recordings through real shared memory and worker processes.
- Prefer `acquire_recording(TEST_DATA)` / `acquire_recording(SAMPLE_DATA)` and `poe test-reference`.
