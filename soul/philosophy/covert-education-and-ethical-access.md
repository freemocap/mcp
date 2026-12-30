---
id: philosophy/covert-education-and-ethical-access
title: Covert Education, AGPL Copyleft & Ethical Democratization
type: philosophy
audience: [user, student, developer, ai]
repos: [freemocap]
provenance: distilled-from-video
status: active
tags: [soul/philosophy, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: FreeMoCap uses AGPL copyleft and "covert education" so using the tool teaches users how markerless vision works, countering black-box surveillance monopolies while respecting the distinct ethics of science vs. animation.
justified_by:
  - "[[mission-and-open-science]]"
derived_from:
  - "[[2021-2024-early-strategy-and-podcasts]]"
  - "[[2026-state-of-the-skelly]]"
sources:
  - kind: youtube
    title: "BOOM Podcast — Your Friendly Neighborhood Markerless Motion Capture"
    url: "https://www.youtube.com/watch?v=kw3hYndzzac"
    timestamp: "00:17:24"
  - kind: youtube
    title: "VFX Futures Podcast — The FreeMoCap Project"
    url: "https://www.youtube.com/watch?v=Bqt8ZC5C4h8"
    timestamp: "00:26:05"
  - kind: youtube
    title: "Planning and Roadmapping FreeMoCap (2021)"
    url: "https://www.youtube.com/watch?v=JKN0nhn5-s8"
    timestamp: "01:32:50"
  - kind: youtube
    title: "2024-08-12 NSF POSE Proposal Update"
    url: "https://www.youtube.com/watch?v=fx6aZ5qqpCk"
    timestamp: "00:33:32"
---

# Covert Education, AGPL Copyleft & Ethical Democratization

## Covert Education: Using the Tool Teaches How It Works

Unlike proprietary motion capture vendors whose pricing depends on keeping their pipeline an opaque black box (`Bqt8ZC5C4h8 @ 00:26:05`), FreeMoCap practices **covert education** (`kw3hYndzzac @ 00:17:24`, `fx6aZ5qqpCk @ 00:33:32`):

- Using FreeMoCap exposes the real building blocks of modern computer vision, epipolar geometry, calibration, and biomechanics from top to bottom.
- Documentation, curriculum (`FreeMoCap University`), and AI assistance (`SkellyBot` / `freemocap-mcp`) are treated as first-class engineering deliverables held to the same rigor as code.

## AGPL Copyleft & Counterweight Against Surveillance Monopolies

FreeMoCap adopted the **AGPL** copyleft license—inspired by Blender and the GNU Free Software movement—to prevent proprietary enclosure and allow open-source researchers to collaborate freely (`JKN0nhn5-s8 @ 02:01:22`).

Jon Matthis addresses surveillance concerns directly (`JKN0nhn5-s8 @ 01:32:50`, `kw3hYndzzac @ 00:31:51`):
- Withholding open markerless tracking will not stop mega-tech corporations or governments from deploying it behind closed doors.
- The strongest civic defense is putting transparent tools into everyday hands so people understand how video-based tracking works—and enabling public scrutiny of **skin-tone and body-type accuracy biases** that leaderboard-driven computer vision benchmarks routinely overlook (`kw3hYndzzac @ 00:34:17`).

## Ethical Boundary Between Scientists and Artists

FreeMoCap serves both scientists and artists without confusing their workflows (`JKN0nhn5-s8 @ 01:34:03`):
- **Scientists** are bound by measurement ethics—they may inspect, filter transparently, and report uncertainty, but must never fabricate or hand-reposition a tracked joint to make a plot look prettier.
- **Animators and VFX artists** legitimately exaggerate, retarget, and stylize motion downstream (for example in Blender). Keeping core measurement faithful and delegating artistic stylization downstream lets one honest pipeline serve both communities.
