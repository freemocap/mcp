---
id: invariant/recording-contract-and-provenance
title: Recording Folder Contract, Non-Mutating Reads, and Stage Provenance
type: invariant
audience: [developer, ai]
repos: [freemocap, skellycam, skellyblender]
provenance: canonical
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
summary: Read-only inventory must never mutate recordings or create folders; handle canonical and compatibility layouts without guessing on ambiguity; keep capture, stage provenance, and export metadata distinct.
governs:
  - repo/freemocap
  - repo/skellycam
  - build/data-contracts
justified_by:
  - "[[mission-and-open-science]]"
sources:
  - kind: repo-doc
    title: "repos/freemocap/RECORDING_CONTRACT.md"
---

# Invariant: Recording Contract & Stage Provenance

## Rules

1. **Read-only inspection never mutates disk:** Inspecting or listing a recording must never create directories, rename files, or modify user data. Optional `exports/` folders are created lazily only on export.
2. **Respect hybrid layouts, never guess on ambiguity:** Real recordings mix canonical (`videos/synchronized/`, `<id>_calibration.toml`, `<id>_recording_info.json`) and compatibility (`synchronized_videos/`, `<id>_camera_calibration.toml`, `<id>_info.json`) paths. Never declare a folder "legacy" because one old file exists, and **never** silently pick an arbitrary first Parquet or TOML when multiple candidates conflict — report the ambiguity explicitly.
3. **Preserve scope separation:**
   - Capture metadata (`<id>_recording_info.json` capture fields + timing sidecars) is owned by capture and never overwritten by mocap processing options.
   - Stage provenance in Parquet records *actual* resolved settings, defaults baseline, input fingerprints, and software identity for each published stage — user UI preferences are defaults for future runs, never proof of how an existing recording was processed.
   - Re-running a downstream stage (e.g. filtering) must preserve upstream observation provenance intact.
