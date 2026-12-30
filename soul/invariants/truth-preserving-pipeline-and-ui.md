---
id: invariant/truth-preserving-pipeline-and-ui
title: Truth-Preserving Pipeline, CPU Accessibility & Frame-Exact UI Invariants
type: invariant
audience: [developer, student, ai]
repos: [freemocap, skellytracker, skellyforge]
provenance: distilled-from-video
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Keep ML inference strictly in visually verifiable 2D detection, preserve CPU-only post-hoc accessibility, never rely on browser video elements for synchronized frame playback, and always show real disk paths in the UI.
governs:
  - repo/freemocap
  - repo/skellytracker
  - repo/skellyforge
justified_by:
  - "[[mission-and-open-science]]"
  - "[[covert-education-and-ethical-access]]"
derived_from:
  - "[[2025-2026-v2-engineering-livestreams]]"
sources:
  - kind: youtube
    title: "[2025-08-07 - Livestream] Truth-Preserving Operations"
    url: "https://www.youtube.com/watch?v=GZl0apGwnxY"
    timestamp: "02:37:47"
  - kind: youtube
    title: "[Raw Livestream] 2026-30-03 - Empirical vs Aesthetic Reconstruction"
    url: "https://www.youtube.com/watch?v=sW4YLRE5aTA"
    timestamp: "01:55:30"
  - kind: youtube
    title: "[Livestream] 2026-05-16 - CPU Accessibility & Showing Disk Paths"
    url: "https://www.youtube.com/watch?v=STdTP3u3E28"
    timestamp: "00:59:09"
  - kind: youtube
    title: "2026-03-31 FreeMoCap UI dev planning - Frame-Exact Playback"
    url: "https://www.youtube.com/watch?v=Pk2EJZtMzyM"
    timestamp: "00:09:02"
---

# Truth-Preserving Pipeline, CPU Accessibility & Frame-Exact UI Invariants

## 1. Truth-Preserving Measurement Over Learned Hallucination
- **Isolate ML to visually verifiable 2D detection (`GZl0apGwnxY @ 02:37:47`, `sW4YLRE5aTA @ 01:55:30`):** Every downstream 3D triangulation, ChArUco ground-plane alignment, gap-fill, Butterworth filter, and rigidification step must be transparent and truth-preserving. Do not smuggle opaque generative/diffusion priors or aesthetic mesh-hallucination (e.g., SMPL-X / animated Gaussian splatting) into Core scientific measurement.
- **Physical ChArUco calibration for SI metric units (`GZl0apGwnxY @ 01:18:04`):** Self-calibration from body proportions may approximate relative scale, but physical ChArUco calibration remains mandatory whenever veridical SI millimeters matter.
- **USB reboot resilience via reprojection verification (`kkj2Ba7TcHY @ 00:28:41`):** Because OS reboots reorder USB camera indices, verify camera-to-calibration mapping via candidate triangulation permutations minimizing reprojection error.

## 2. Real-Time Feedback vs. Post-Hoc Scientific Rigor
- **Real-time pipeline (`STdTP3u3E28 @ 00:32:24`, `sW4YLRE5aTA @ 01:43:45`):** Uses causal frame-by-frame filtering (One-Euro) and fast GPU detectors (RTMPose) to give instant ChArUco/skeleton feedback during setup—critical because >90% of new users walk away on silent failure instead of asking for help.
- **Post-hoc pipeline (`STdTP3u3E28 @ 00:32:24`, `kkj2Ba7TcHY @ 00:24:28`, `00:34:13`):** Operates as a typed data-flow graph (analogous to Blender Geometry Nodes) over the full recording, enabling non-causal Butterworth filtering, accuracy-first trackers, non-destructive `run_id` reprocessing, and a single tidy long-format Parquet source of truth (with CSV/NPY as derived exports).
- **Non-negotiable CPU-only path (`STdTP3u3E28 @ 00:59:09`):** Even as CUDA/GPU pipelines advance, FreeMoCap MUST always retain a working CPU-only post-hoc option as part of its Foundation accessibility mission.

## 3. Transparent, Frame-Exact UI & AI Engineering Standards
- **No `<video>` tags for synchronized inspection (`Pk2EJZtMzyM @ 00:09:02`):** Browser `<video>` elements drift by 4–6 frames; stream discrete synchronized frames paired with 3D data blobs over WebSocket.
- **Show real disk paths & PIDs (`STdTP3u3E28 @ 01:25:46`):** Never hide on-disk files behind consumer-app magic—whenever the user interacts with a file on disk, display its real path on the frontend so the UI teaches users how their data lives on disk.
- **Progressive disclosure & clean CSS (`Pk2EJZtMzyM @ 00:01:16`, `STdTP3u3E28 @ 01:11:55`):** Keep primary actions clean above the fold; tuck cheat sheets and data-model docs below the scroll line; prefer maintainable custom CSS over heavy third-party component frameworks.
- **Whiteboard Defense + Vectorization Passes (`kkj2Ba7TcHY @ 00:02:02`, `00:14:50`, `00:04:27`):** AI coding agents routinely introduce scalar frame loops and blocking calls; counter with explicit vectorization passes, Qualisys ground-truth regression datasets, and the requirement that any contributor can draw and defend every architectural layer on a whiteboard.
