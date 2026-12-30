---
id: philosophy/commodity-hardware-and-v2-evolution
title: Commodity Hardware Resilience & Evolution from v0/v1 to v2
type: philosophy
audience: [user, developer, ai]
repos: [freemocap, skellycam, skellytracker, skellyforge]
provenance: distilled-from-video
status: active
tags: [soul/philosophy, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Why FreeMoCap standardizes on generic UVC webcams over proprietary depth sensors, targets single-click installers, and refactored v0/v1 monoliths into the v2 fractal polyrepo with hot-swappable trackers and realtime + posthoc pipelines.
justified_by:
  - "[[mission-and-open-science]]"
  - "[[knowledge-free-labor-expensive]]"
derived_from:
  - "[[2026-state-of-the-skelly]]"
  - "[[2021-2024-early-strategy-and-podcasts]]"
supersedes:
  - "[[2021-2024-early-strategy-and-podcasts]]"
sources:
  - kind: youtube
    title: "State of the Skelly 2022-09-23 — Generic Webcams vs Depth Sensors"
    url: "https://www.youtube.com/watch?v=BsIHmZYT_Vg"
    timestamp: "02:40:08"
  - kind: youtube
    title: "State of the Skelly 2024-08-09 — Fractal Polyrepo Architecture"
    url: "https://www.youtube.com/watch?v=CNtzmHqmimU"
    timestamp: "00:04:19"
  - kind: youtube
    title: "2026 State of the Skelly Address — v2 Refactor & Hot-Swappable Models"
    url: "https://www.youtube.com/watch?v=VJrwao11HwA"
    timestamp: "00:28:58"
  - kind: youtube
    title: "2026 State of the Skelly Address — 90% CLI Drop-Off"
    url: "https://www.youtube.com/watch?v=VJrwao11HwA"
    timestamp: "00:38:06"
---

# Commodity Hardware Resilience & Evolution from v0/v1 to v2

## Why Generic UVC Webcams ("The World's Worst Cameras")

FreeMoCap deliberately standardizes on cheap, generic UVC USB cameras rather than building its core around proprietary depth or LiDAR sensors like Kinect or Intel RealSense (`BsIHmZYT_Vg @ 02:40:08`, `VJrwao11HwA @ 01:16:50`):

- Proprietary depth hardware is routinely discontinued by vendors, stranding scientific labs and indie creators.
- Standard RGB cameras that "turn light into a square of voltages 30 times per second" are ubiquitous and future-proof. Higher-end synchronized cameras can always be added on top without locking out low-cost setups.
- **USB bandwidth rule of thumb (`BsIHmZYT_Vg @ 00:43:14`):** Plug each webcam directly into its own host USB port and offload low-bandwidth peripherals (mouse, keyboard, audio) to a USB hub.

## Single-Click Accessibility vs. CLI Attrition

Requiring a terminal command to install or launch software knocks out **roughly 90% of potential users** (`VJrwao11HwA @ 00:38:06`). Shipping code-signed, single-click standalone installers alongside the React/Electron desktop UI is therefore a core mission requirement, not cosmetic polish.

## What v2 Supersedes from v0 (2021–2022) and v1 (2023–2025)

FreeMoCap's **principles** (AGPL copyleft, detector-agnostic interfaces, commodity cameras, Universal Design, Blender downstream export) stayed continuous from 2021 to 2026—while its **architecture** underwent a deliberate, near-total refactor (`VJrwao11HwA @ 00:28:58`, `CNtzmHqmimU @ 00:04:19`):

| Subsystem | Historical v0 / v1 (`historical` / `superseded`) | Active v2 Architecture (`active`) |
| --- | --- | --- |
| **Repo layout** | Monolithic repo (`v0`), then initial micro-repo split starting with `SkellyCam` (`v1.0`, `JkqKDZHo2Wk @ 00:25:03`) | Fractal polyrepo: thin `freemocap` Core composing standalone `skellycam`, `skellytracker`, `skellyforge`, `freemocap_blender_addon` |
| **Platform & 2D tracking** | Windows + NVIDIA CUDA OpenPose MVP (`JKN0nhn5-s8 @ 01:38:35`), then MediaPipe-centered `v1` (`BsIHmZYT_Vg @ 00:16:19`) | Cross-platform CPU/GPU with hot-swappable 2D detectors (`skellytracker`: RTMPose, ViTPose, DeepLabCut, MediaPipe optional) (`VJrwao11HwA @ 01:16:50`) |
| **Execution mode** | Post-hoc-only recording + audio clap sync (`JKN0nhn5-s8 @ 02:04:34`) | Real-time 3D reconstruction **while simultaneously** recording full-resolution, full-framerate video for post-hoc processing (`VJrwao11HwA @ 00:34:28`) |
| **Calibration & geometry** | External `aniposelib` dependency (`BsIHmZYT_Vg @ 02:32:37`) | Independent calibration & 3D reconstruction owned by `skellyforge` |
| **Recording data model** | Ad-hoc v1 folder / `.npy` outputs | Breaking v2 contract: Parquet database for intermediate data, tidy CSVs, and explicit provenance metadata (`VJrwao11HwA @ 00:39:54`) |
| **Frontend** | PyQt / OpenGL GUI (`skelly_viewer`) | React / Electron frontend over Python FastAPI backend (`VJrwao11HwA @ 00:34:28`) |
