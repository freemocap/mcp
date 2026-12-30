---
id: philosophy/v0-v1-lessons-and-engineering-culture
title: v0/v1 Lessons Learned, PR Review Culture & Enduring Engineering Norms
type: philosophy
audience: [developer, student, ai]
repos: [freemocap, skellycam, skellyforge, skellyblender]
provenance: distilled-from-video
status: active
tags: [soul/philosophy, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Why v1 hit architectural walls ("1.0 logjam", PyQt concurrent Python, gui_state tendrils, opaque .npy arrays) and the enduring engineering norms forged from them — computation over inference, stage observability, Time-to-Skeleton, pure-visualization Blender terminus, and readable net-negative PRs.
governs:
  - repo/freemocap
  - repo/skellyblender
justified_by:
  - "[[mission-and-open-science]]"
  - "[[knowledge-free-labor-expensive]]"
derived_from:
  - "[[2022-2024-v0-v1-archaeology]]"
supersedes:
  - "[[2022-2024-v0-v1-archaeology]]"
sources:
  - kind: youtube
    title: "FreeMoCap Pipeline Planning - 0 (Computation over Inference)"
    url: "https://www.youtube.com/watch?v=eVjpWXhVy-c"
    timestamp: "00:47:03"
  - kind: youtube
    title: "FreeMoCap Pipeline planning - 1 (Stage Observability)"
    url: "https://www.youtube.com/watch?v=FryuMnOwOvU"
    timestamp: "01:22:42"
  - kind: youtube
    title: "FreeMoCap PR Reviews (#562, #552, #536)"
    url: "https://www.youtube.com/watch?v=tJiyBXOABZk"
    timestamp: "00:56:43"
  - kind: youtube
    title: "Adding Visualization tool panels to the FreeMoCap Blender Addon"
    url: "https://www.youtube.com/watch?v=d7RFbnvCclk"
    timestamp: "00:13:35"
  - kind: youtube
    title: "2024-03-04 Cat Mocap Pipeline Planning (Non-Human Mocap)"
    url: "https://www.youtube.com/watch?v=BfF_z4Jpruk"
    timestamp: "00:21:02"
---

# v0/v1 Lessons Learned, PR Review Culture & Enduring Engineering Norms

## Why v1 Hit Architectural Walls (`historical` / `superseded` Context)

FreeMoCap v2's strict boundaries were forged directly from real failure modes encountered between 2021 and 2024:

- **The "1.0 logjam" (`WoqeG2nS8UM @ 00:20:02`):** A singular central pipeline assuming one standard output per recording broke down once multi-tracker, multi-person, and non-destructive reruns needed to coexist.
- **"Concurrent Python land" in PyQt (`VK1gcdzoYpo @ 03:01:37`, `tJiyBXOABZk @ 01:29:03`, `0k-jvAz8NDI @ 01:35:42`):** Mixing `PySide6`/`QThread`, multiprocessing, and `asyncio` inside one Python GUI caused orphaned worker threads, zombie camera port locks, and UI freezes—driving the shift to a strict FastAPI + React/Electron client-server boundary prototyped first in SkellyCam (`RTghWMXL3OI @ 00:36:13`).
- **`gui_state` tendrils & `__init__.py` side effects (`tJiyBXOABZk @ 00:09:05`, `00:17:04`):** Passing GUI state through 17 core files tangled UI and math; running logging/filesystem side effects inside `__init__.py` duplicated setup across multiprocessing workers.
- **Inscrutable monolithic `.npy` arrays (`XpQGVqXCSMk @ 00:02:14`):** Packing 543+ body/hand/face trajectories into one unlabeled NumPy array was unreadable to outsiders—driving v2's self-describing Parquet + tidy CSV recording contract.

## Enduring Engineering Norms & PR Culture (`active`)

1. **"Computation over inference" (`eVjpWXhVy-c @ 00:47:03`):** FreeMoCap rejects monocular 2D-to-3D neural lifting in Core, insisting on multi-camera projective geometry and triangulation because deterministic computation is truth-preserving.
2. **Data-agnostic vs. data-aware cleaning (`FryuMnOwOvU @ 00:11:18`):** Separate generic time-series signal cleaning (smoothing, filtering, gap filling) from anatomical skeleton-aware cleaning (virtual markers, rigid segment constraints).
3. **"Show me if it worked" stage observability (`FryuMnOwOvU @ 01:22:42`):** Every pipeline stage must emit inspectable diagnostics and observables rather than silent black-box outputs; reject bad 2D keypoints via 3D reprojection error rather than incomparable model-specific confidence scores (`00:42:41`).
4. **Blender add-on as pure visualization/export terminus (`d7RFbnvCclk @ 00:13:35`, `eVjpWXhVy-c @ 00:56:31`):** Keep heavy geometry and biomechanics calculations upstream in `skellyforge`; the Blender add-on visualizes and exports already-computed data with minimal dependencies.
5. **Time-to-Skeleton (TTS) (`ZKzBVvO3sUc @ 00:08:51`):** Measure real-world ergonomics end-to-end—from unpacking cameras out of a backpack to viewing a reconstructed 3D skeleton—and label physical cameras with **non-ordinal colors** (not numbers/letters) since USB device indices shift across ports (`VK1gcdzoYpo @ 00:19:06`).
6. **Readable, net-negative PR culture (`tJiyBXOABZk @ 00:56:43`, `01:05:21`, `01:39:31`):** Use self-explanatory full identifier names and explicit type hints to be kind to students reading the repo for the first time; prize net-negative diffs that delete boilerplate and dead code; treat thorough, blunt scientific code review as care for contributor craft.
7. **Non-human & animal mocap generalizability (`BfF_z4Jpruk @ 00:21:02`, `00:33:27`):** Because 3D geometry is cleanly decoupled from 2D detection, FreeMoCap tracks non-human subjects (juggling balls, cats, ferrets) natively via custom anatomically rigid DeepLabCut marker sets.
