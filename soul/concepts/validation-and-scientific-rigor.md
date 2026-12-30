---
id: concept/validation-and-scientific-rigor
title: Scientific Validation, Accuracy, Tracker Tradeoffs & Honest Limits
type: concept
audience: [student, user, developer, ai]
repos: [freemocap, skellytracker, skellyforge]
provenance: distilled-from-video
status: active
tags: [soul/concept, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Quantitative Qualisys validation findings from Aaron Cherian's dissertation ($120 webcams vs. $250k lab: <30 mm gait RMSE, 2-5 deg sagittal angles), task-dependent RTMPose/MediaPipe/ViTPose tradeoffs, and honest error boundaries.
explains:
  - concepts/accuracy-and-limits
  - concepts/calibration
justified_by:
  - "[[mission-and-open-science]]"
derived_from:
  - "[[2024-2025-validation-and-hmn-lectures]]"
sources:
  - kind: dissertation
    title: "Validation dissertation of the FreeMoCap markerless system for motion analysis — Aaron T. Cherian"
    url: "https://hdl.handle.net/2047/D20859645"
  - kind: youtube
    title: "Validation dissertation of the FreeMoCap markerless system | Cherian, Aaron T."
    url: "https://www.youtube.com/watch?v=qCC9H3csFxk"
    timestamp: "00:14:35"
  - kind: youtube
    title: "HMN25-04 - Epistemology, postural control, and FreeMoCap data analysis"
    url: "https://www.youtube.com/watch?v=hCSj2z25rJ8"
    timestamp: "00:37:35"
---

# Scientific Validation, Accuracy, Tracker Tradeoffs & Honest Limits

FreeMoCap is built around **metrological honesty**: empirical conclusions are only as trustworthy as the weakest step in the epistemological chain (`T2CxbB5DrAs @ 00:11:13`), and FreeMoCap isolates stochastic ML to visually verifiable 2D overlays followed by deterministic 3D geometry (`hCSj2z25rJ8 @ 00:50:41`).

## Quantitative Qualisys Validation (Aaron T. Cherian's Dissertation, `qCC9H3csFxk`)

All dissertation datasets were recorded simultaneously with **six `$20` USB webcams (`$120` total)** running FreeMoCap and a **`~$250,000` Qualisys** marker-based optical system (`qCC9H3csFxk @ 00:14:35`, `00:49:57`):

- **Treadmill gait (6 healthy adults, walking → light jog):**
  - **Lower-limb 3D joint position RMSE:** **`< 30 mm`** (largest error at the hip; squarely within the 15–50 mm markerless literature range—and comparable to marker-based systems' own **20–30 mm** soft-tissue/marker error against biplanar videoradiography, `00:17:05`, `01:13:21`).
  - **Sagittal joint angle RMSE (hip, knee, ankle):** **`2°–5°`**—within McGinley's clinically acceptable threshold (except ViTPose ankle angles reaching `~6°` at top speed, `00:19:43`).
  - **Spatiotemporal agreement (ICC):** Excellent overall, tapering to good/moderate at fastest jogging speeds; **30 fps cameras impose a `33 ms` temporal resolution floor** (`00:24:30`).
- **Quiet-standing balance (60 s mCTSIB: eyes open/closed, firm vs. foam):** Only MediaPipe-derived trajectories preserved subtle center-of-mass path-length increases across difficulty conditions (`00:38:30`).
- **Non-able-bodied / Prosthetic tracking:** Standard pose models are trained on able-bodied humans and fail on prostheses; splicing a custom **DeepLabCut** transfemoral-prosthesis model onto full-body **RTMPose** resolved `6.35 mm` length, `2.8°` ankle, and `3°` foot-progression adjustments in rank order (`00:41:41`), while revealing that hip-center errors still propagate from the adjacent spliced leg (`00:46:01`).

## Task-Dependent 2D Tracker Tradeoffs (No Single "Best" Model)

| 2D Tracker | Empirical Strengths (`qCC9H3csFxk`) | Empirical Caveats / Failure Modes |
| --- | --- | --- |
| **RTMPose** | Smallest dynamic gait position error; true anthropometric scale matching Qualisys | Unsmoothed 2D jitter inflates quiet-standing COM path length/velocity unless filtered (`00:34:03`) |
| **MediaPipe** | CPU-accessible; preserves subtle quiet-standing balance sway increases via built-in One-Euro filter | Built-in One-Euro filter creates SPM velocity-transition error clusters at peak gait hip/knee excursion (`00:21:01`) |
| **ViTPose** | Strong whole-body coverage | Reconstructs subjects **2%–4% larger** (`~0.96` scale bias) with elevated vertical ankle/toe error (`00:25:45`) |

## Dominant Error Sources & Scientific Practice

1. **Calibration geometry & inertial frame:** Verify known ChArUco square spacing (`58 mm`, `ezeMpNFrZ4c @ 00:48:09`) and transform pixel coordinates into a gravity-aligned inertial frame (`01:18:27`).
2. **Camera count, sync & frame rate:** More viewpoints reduce occlusion up to host USB bandwidth limits (`qCC9H3csFxk @ 00:10:27`); 30 fps caps temporal resolution at 33 ms.
3. **2D detector overconfidence:** Neural pose estimators emit high-confidence "ghost skeletons" in cluttered backgrounds (`jufdG2_tPdQ @ 00:40:26`); always inspect 2D/3D overlays ("observability", `BNCl8gE09rY @ 00:34:45`).
4. **Re-record over post-hoc rescue (`hCSj2z25rJ8 @ 00:37:35`):** If lighting, contrast, occlusion, or calibration spoiled a capture, learn the setup lesson and re-record instead of trying to salvage bad data downstream.
