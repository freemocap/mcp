---
id: diagnostic/capture-setup-and-kinematics-guide
title: Practical Capture Setup, Camera Geometry & Kinematic Analysis Guide
type: diagnostic
audience: [user, student, developer, ai]
repos: [freemocap, skellycam, skellytracker, skellyforge]
provenance: distilled-from-video
status: active
tags: [soul/diagnostic, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: End-to-end field guide distilled from FreeMoCap setup sessions, Q&As, and kinematic workshops — covering USB ports, portrait camera arcs, exposure, clothing, ChArUco sweeping, and Python post-processing pitfalls.
troubleshoots:
  - concepts/cameras-and-sync
  - concepts/calibration
  - concepts/tracking
  - repo/skellycam
  - repo/freemocap
derived_from:
  - "[[2022-2025-setup-qa-kinematics-and-skellybot]]"
sources:
  - kind: youtube
    title: "Helping set up Steen Harsted's FreeMoCap station! (2023-01-07)"
    url: "https://www.youtube.com/watch?v=8G7x-bu2v9c"
    timestamp: "00:16:16"
  - kind: youtube
    title: "FreeMoCap Q&A with Kiley (2022-12-22)"
    url: "https://www.youtube.com/watch?v=_OaMxPCoDO8"
    timestamp: "00:58:54"
  - kind: youtube
    title: "Exploratory analysis of FreeMoCap kinematic data (2022-11-11)"
    url: "https://www.youtube.com/watch?v=-BW9weOyG4A"
    timestamp: "01:01:14"
  - kind: youtube
    title: "Recording full-body gait kinematics on an in-home treadmill (2025-01-14)"
    url: "https://www.youtube.com/watch?v=-AfmVW1gZ9A"
    timestamp: "00:07:10"
---

# Practical Capture Setup, Camera Geometry & Kinematic Analysis Guide

Treat well-lit, frame-synchronized raw camera videos as your **primary scientific record** (`8G7x-bu2v9c @ 00:50:42`): calibration, 2D tracking, and 3D biomechanics can always be reprocessed later as models improve, but blurry or occluded raw video cannot be salvaged.

## 1. Camera Placement, Orientation & USB Hygiene
- **Direct USB ports (`GxKmyKdnTy0 @ 00:09:49`):** Plug each webcam directly into its own host USB port; offload low-bandwidth peripherals (mouse, keyboard) onto a USB hub so cameras never starve for bandwidth.
- **3+ cameras with wide angular spacing (`8G7x-bu2v9c @ 00:16:16`, `01:05:44`):** Two cameras can triangulate geometrically, but self-occlusion breaks two-view tracking routinely. Wide separation dampens ray-intersection triangulation noise; in tight rooms, use an **amphitheater semi-circle arc** facing the volume (`GxKmyKdnTy0 @ 00:13:33`).
- **Portrait orientation & eye-level angles (`GxKmyKdnTy0 @ 00:19:39`, `8G7x-bu2v9c @ 00:22:24`, `00:25:33`):** Standing humans are portrait-shaped—rotate cameras to portrait so pixels go to the subject, not empty walls. Avoid steep ceiling-mounted overhead angles (2D networks are trained on eye-level human photos) and keep the subject's **head and full silhouette** visible (holistic detectors like MediaPipe anchor off the face/head).
- **Treadmill gait (`O2f5M6oEzQc @ 00:57:04`):** Never put all treadmill cameras front-on (causes heel swing hiccups); include a clean **sagittal (side) view** alongside oblique/rear angles.
- **External cameras (`GxKmyKdnTy0 @ 00:12:16`):** Any camera hardware (e.g., GoPros) works for post-hoc reconstruction if imported videos are frame-perfectly synchronized with identical frame counts.

## 2. Lighting, Exposure, Clothing & Environment
- **Bright room + low manual exposure (`_OaMxPCoDO8 @ 00:58:54`, `-AfmVW1gZ9A @ 00:07:10`):** Maximize scene lighting and drop exposure (SkellyCam heuristic: find ~127 mean luminance, then drop one stop darker) to freeze motion blur.
- **The human single-frame test (`_OaMxPCoDO8 @ 01:03:45`):** Pause a single video frame—if *you* cannot clearly pinpoint a joint like the wrist, the neural network will fail too.
- **Clothing & backgrounds (`_OaMxPCoDO8 @ 01:05:34`, `GxKmyKdnTy0 @ 00:14:10`):** Wear fitted clothes exposing major joints (tank top + shorts) with strong contrast against the floor/background, simplify busy clutter, and **cover mirrors** so detectors never lock onto reflections.

## 3. Calibration & Post-Capture Verification
- **Board choice & sweeping (`-AfmVW1gZ9A @ 00:20:43`, `GxKmyKdnTy0 @ 00:30:12`, `00:31:27`):** A `3×5` ChArUco board prints larger, easier-to-resolve squares on standard paper than `5×7`; measure one black square in `mm`. Cameras only need **pairwise overlapping views** (not all cameras seeing the board simultaneously); sweep and rotate the board across the volume to sample lens distortion and defeat specular glare. Reuse a saved calibration indefinitely as long as cameras do not move (`8G7x-bu2v9c @ 01:39:12`).
- **Verify timestamps & geometric reprojection (`GxKmyKdnTy0 @ 00:32:25`, `8G7x-bu2v9c @ 00:39:34`):** Confirm frame-number-vs-time curves overlap linearly (~33 ms intervals at 30 fps). Reject corrupted 2D keypoints using **multi-view geometric reprojection error**, never neural-network confidence scores alone.

## 4. Python Kinematic Analysis Hygiene (`-BW9weOyG4A`)
- **World alignment (`01:01:14`):** Raw triangulated 3D data starts in Camera 0's frame; align to a gravity-aligned ground plane before computing vertical or balance metrics.
- **Weighted COM (`01:13:16`):** Compute whole-body Center of Mass via anthropometric segment mass weights (Winter 1995), never an unweighted mean of keypoints; sanity-check orientation by verifying COM projects inside the single-leg Base of Support.
- **Filter BEFORE differentiating (`01:21:58`):** Smooth and apply rigid-segment constraints *before* running `np.diff`—differentiating raw noisy 3D positions explodes into unusable velocity/acceleration spikes.
