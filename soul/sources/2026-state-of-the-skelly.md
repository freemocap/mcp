---
id: source/2026-state-of-the-skelly
title: Source — 2026 State of the Skelly Address (FreeMoCap Foundation Annual Update)
type: source
audience: [user, student, developer, ai]
repos: [freemocap]
provenance: distilled-from-video
status: active
tags: [soul/source, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Jon Matthis's 78-minute 2026 annual update covering FreeMoCap's 5-year history, maintainer energy, academic-exit patchwork finances, the v2 refactor (React/Electron, realtime+posthoc, Parquet, hot-swappable trackers), BDFSPoT/SKEPs, and FreeMoCap University.
related:
  - "[[mission-and-open-science]]"
  - "[[knowledge-free-labor-expensive]]"
  - "[[jon-matthis-and-origin-story]]"
  - "[[governance-and-sustainability]]"
  - "[[commodity-hardware-and-v2-evolution]]"
sources:
  - kind: youtube
    title: "2026 State of the Skelly Address (FreeMoCap Foundation Annual Update)"
    url: "https://www.youtube.com/watch?v=VJrwao11HwA"
    timestamp: "00:00:00"
---

# Source Card: 2026 State of the Skelly Address

- **Video:** `https://www.youtube.com/watch?v=VJrwao11HwA` (78 min, Feb 2026)
- **Speaker:** Jonathan Samir Matthis (Creator & President, FreeMoCap Foundation)

## Key Timestamped Anchors

- **`[00:00:39]`** FreeMoCap Foundation 501(c)(3) IRS-certified public charity mission and 5-year milestone.
- **`[00:03:25]` / `[00:04:15]`** Abbreviated project timeline: 2017 OpenPose → 2019 Northeastern → March 2020 COVID quarantine → transitioning into open source inspired by Blender (*"the open source community is what the scientific community pretends to be"*).
- **`[00:04:49]`** Early demos: Jan 2021 4-cam OpenPose, Meowmaline, Purple Monkey (*This is FreeMoCap*) & Epic MegaGrant, Sept 2023 v1.1 through v1.7 ground-plane calibration.
- **`[00:10:47]` / `[00:11:24]`** Nadia Eghbal's *Working in Public*: maintainer energy as the primary scarce resource; embracing the core tension between high-performance research software and 13-year-old accessibility.
- **`[00:15:02]`** Community & adoption snapshot (4,500–6,000 GitHub stars, 3,000+ Discord members, 10,000+ global users across 140 countries via opt-in `skellypings`).
- **`[00:19:54]` / `[00:21:44]` / `[00:25:59]`** Academic employment subsidy ending June 30, 2026; patchwork open-source financial strategy (custom lab contracts like animal eye-tracking, grants, sponsorships, SkellyShop) under *"knowledge is free, labor is unbelievably expensive"*.
- **`[00:28:58]` / `[00:34:28]`** FreeMoCap v2 near-total refactor for contributor-readiness: React/Electron frontend, Python FastAPI backend, SkellyCam 2.0, real-time 3D reconstruction alongside full-resolution/full-framerate post-hoc recording.
- **`[00:38:06]` / `[00:39:54]`** Code-signed single-click installer priority (CLI eliminates ~90% of potential users) and intentional breaking v2 data model (tidy CSVs, `config.yaml`, Parquet intermediate database).
- **`[00:42:20]` / `[00:43:32]`** Governance via Python-style **SKEPs** and **BDFSPoT** (Benevolent Dictator for a Set Period of Time, targeting ~2031 decentralization).
- **`[00:49:01]` / `[00:53:51]`** Envisioned **FreeMoCap University** modular curriculum + **SkellyBot** AI onboarding middle layer (`vibe-check-only` aspiration).
- **`[01:02:18]` / `[01:04:42]` / `[01:08:21]` / `[01:16:50]`** Clinical validation & multi-year FDA 510(k) certification target (not yet FDA-cleared today; Aaron Cherian's dissertation as step 1 toward $500 hospital gait labs and low-cost prosthetics fitting), *"anything infinitely duplicable we don't charge for"*, and removing MediaPipe lock-in for hot-swappable 2D trackers (DeepLabCut, RTMPose, ViTPose).
