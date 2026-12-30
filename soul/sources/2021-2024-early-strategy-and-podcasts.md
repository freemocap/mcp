---
id: source/2021-2024-early-strategy-and-podcasts
title: Source — 2021–2024 Early Strategy, Flagship Podcasts & NSF POSE Archive
type: source
audience: [student, developer, ai]
repos: [freemocap]
provenance: distilled-from-video
status: historical
tags: [soul/source, era/v0-2021-2022, status/historical]
era: v0-2021-2022
summary: Chronological anchor card for FreeMoCap's 2021–2024 strategic talks, BOOM & VFX Futures podcasts, early State of the Skelly addresses, and 2024 NSF POSE updates — distinguishing timeless mission values from superseded v0/v1 technical details.
related:
  - "[[mission-and-open-science]]"
  - "[[covert-education-and-ethical-access]]"
  - "[[commodity-hardware-and-v2-evolution]]"
  - "[[governance-and-sustainability]]"
sources:
  - kind: youtube
    title: "Planning and roadmapping the @freemocap project! (2021-07-23)"
    url: "https://www.youtube.com/watch?v=JKN0nhn5-s8"
    timestamp: "00:31:49"
  - kind: youtube
    title: "BOOM Podcast — Your Friendly Neighborhood Markerless Motion Capture (2022-03-16)"
    url: "https://www.youtube.com/watch?v=kw3hYndzzac"
    timestamp: "00:00:38"
  - kind: youtube
    title: "VFX Futures Podcast — The FreeMoCap Project (2022-07-13)"
    url: "https://www.youtube.com/watch?v=Bqt8ZC5C4h8"
    timestamp: "00:21:53"
  - kind: youtube
    title: "State of the Skelly 2022-09-23"
    url: "https://www.youtube.com/watch?v=BsIHmZYT_Vg"
    timestamp: "01:34:07"
  - kind: youtube
    title: "State of the Skelly — 1.0 Rollout (2023-04-15)"
    url: "https://www.youtube.com/watch?v=JkqKDZHo2Wk"
    timestamp: "00:25:03"
  - kind: youtube
    title: "State of the Skelly 2024-08-09 & NSF POSE Proposal Update (2024-08-12)"
    url: "https://www.youtube.com/watch?v=fx6aZ5qqpCk"
    timestamp: "00:33:32"
---

# Source Archive: 2021–2024 Early Strategy, Podcasts & NSF POSE

> **Bi-temporal note:** Technical architecture details in these 2021–2024 talks (Windows/CUDA-only OpenPose MVP, post-hoc-only recording, `aniposelib` calibration, PyQt GUI, speculative DAO governance) are **historical / superseded** by FreeMoCap v2 (`philosophy/commodity-hardware-and-v2-evolution`, `philosophy/governance-and-sustainability`). The underlying mission, ethics, and founder background remain active.

## Key Chronological Anchors

- **2021-07-23 (`JKN0nhn5-s8` — Planning & Roadmapping):**
  - `[00:31:49]` Detector-agnostic interface vision from day one (wrap any 2D video→pixels model).
  - `[00:42:26]` Why raw triangulated 3D keypoints "explode and wibble and wobble" without downstream skeletal constraints.
  - `[01:32:50]` Democratizing markerless vision as civic defense; `[01:34:03]` scientific measurement ethics vs. artistic pose exaggeration; `[02:01:22]` AGPL copyleft rationale.
- **2022-03-16 (`kw3hYndzzac` — BOOM Podcast):**
  - `[00:00:38]` Jon Matthis's philosophy B.A. → perceptuomotor neuroscience path; `[00:07:12]` 2017 OpenPose SIGGRAPH spark; `[00:08:24]` 2020 COVID GoPro pivot; `[00:14:23]` reversing plan to test `$20` USB webcams first.
  - `[00:17:24]` *"If you design the tool correctly, using it teaches you how it works"*; `[00:21:35]` critique of academic incentives ignoring UX/maintenance; `[00:34:17]` CS benchmark blindspots on accuracy and body/skin-tone inclusivity.
- **2022-07-13 (`Bqt8ZC5C4h8` — VFX Futures Podcast):**
  - `[00:21:53]` Packaging open CV into an approachable framework; `[00:26:05]` transparent pipeline vs. proprietary black boxes; `[00:28:35]` candid mid-2022 admission of zero verified external users yet before the v1 rewrite.
- **2022-09-23 (`BsIHmZYT_Vg` — State of the Skelly):**
  - `[00:16:19]` Moving from OpenPose to MediaPipe for hardware-agnostic CPU support; `[00:43:14]` USB bandwidth rule (cameras on direct host ports, peripherals on hubs); `[02:32:37]` beginning to disassemble unmaintained `aniposelib`; `[02:40:08]` generic UVC webcams vs. discontinued Kinect/RealSense.
- **2023-04-15 (`JkqKDZHo2Wk` — State of the Skelly 1.0 Rollout):**
  - `[00:25:03]` First monorepo → micro-repo split (`SkellyCam`); `[00:52:03]` prioritizing encapsulation ("ravioli code") over short-term raw speed; `[01:01:42]` intentionally slow social growth (*Working in Public*); `[01:39:37]` rejecting false scarcity (*"folders full of text files"*).
- **2024-08 (`CNtzmHqmimU`, `fx6aZ5qqpCk`, `ciVeF7IQPxQ` — State of the Skelly & NSF POSE):**
  - `CNtzmHqmimU [00:04:19]` Fractal polyrepo architecture blueprint for v2.
  - `fx6aZ5qqpCk [00:33:32]` Covert education + treating docs as code; `[00:44:28]` categorical rejection of venture capital; `[00:35:21]` speculative 50/50 DAO governance (`vibe-check-only`, later superseded by BDFSPoT + SKEPs).
