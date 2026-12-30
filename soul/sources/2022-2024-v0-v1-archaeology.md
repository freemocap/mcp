---
id: source/2022-2024-v0-v1-archaeology
title: Source — 2022–2024 v0/v1 Development Archaeology (Historical Reference)
type: source
audience: [developer, ai]
repos: [freemocap, skellycam, skellyblender]
provenance: distilled-from-video
status: historical
tags: [soul/source, era/v1-2023-2025, status/historical]
era: v1-2023-2025
summary: Historical source index of Stratum E engineering streams (2022 Alpha GUI, CSV migration, 2024 PR reviews, Pipeline Planning, Time-to-Skeleton, Cat DeepLabCut mocap, and Blender Add-on reviews) explaining why v2 replaced v1.
related:
  - "[[v0-v1-lessons-and-engineering-culture]]"
  - "[[commodity-hardware-and-v2-evolution]]"
sources:
  - kind: youtube
    title: "Chatting about freemocap alpha gui (2022-09-14)"
    url: "https://www.youtube.com/watch?v=0k-jvAz8NDI"
    timestamp: "00:06:05"
  - kind: youtube
    title: "FreeMoCap Pipeline Planning - 0 (2024-03-08)"
    url: "https://www.youtube.com/watch?v=eVjpWXhVy-c"
    timestamp: "00:47:03"
  - kind: youtube
    title: "FreeMoCap PR Reviews (#562, #552, #536) (2024-03-12)"
    url: "https://www.youtube.com/watch?v=tJiyBXOABZk"
    timestamp: "00:56:43"
  - kind: youtube
    title: "2024-08-07 - FreeMoCap Architecture planning"
    url: "https://www.youtube.com/watch?v=WoqeG2nS8UM"
    timestamp: "00:20:02"
---

# Source Archive: 2022–2024 v0/v1 Development Archaeology

> **Bi-temporal warning:** Implementation details from these videos (PyQt/PySide6 GUI, monolithic `.npy` outputs, v1 `gui_state`, v1 single-output pipeline) are **historical / superseded** by FreeMoCap v2. Only the architectural lessons and PR culture promoted into `philosophy/v0-v1-lessons-and-engineering-culture` remain active.

- **`0k-jvAz8NDI` (2022-09-14, RTX Whisper) & `XpQGVqXCSMk` (2022-10-01):** Alpha PyQt rebuild with CTO Endurance, moving away from inscrutable monolithic `.npy` arrays, 6× face-mesh overhead, 256×256 MediaPipe downscaling behavior, and `QThread` shutdown bugs.
- **`VK1gcdzoYpo` (2024-02-22), `RTghWMXL3OI` (2024-05-10) & `ZKzBVvO3sUc` (2024-02-09):** Why PyQt pushed capture into "concurrent Python land", SkellyCam as v2's architectural microcosm, non-ordinal color camera labeling, and the Time-to-Skeleton (TTS) benchmark.
- **`BfF_z4Jpruk` & `UBEy6FkDzAs` (2024-02/03):** Generalizing FreeMoCap to non-human/animal mocap (Pooh the cat) via custom anatomically rigid DeepLabCut marker sets.
- **`eVjpWXhVy-c`, `FryuMnOwOvU`, `tJiyBXOABZk`, `WoqeG2nS8UM`, `d7RFbnvCclk` (2024-03 – 2024-10):** "1.0 logjam", computation over inference, data-agnostic vs. data-aware cleaning, stage observability, readable/net-negative PR culture, and keeping the Blender add-on a pure visualization terminus.
