---
id: concept/freemocap-learning-curriculum
title: FreeMoCap Learning Path & Curriculum Map
type: concept
audience: [student, user, developer]
repos: [freemocap]
provenance: distilled-from-university
status: active
tags: [soul/concept, era/v2-2025-2026, status/active]
summary: Structured 3-level learning path (1000 Intro -> 2000 Optimization -> 3000 Tech/Science/Art specialization) derived from FreeMoCap University and linked to live FreeMoCap concepts and lectures.
explains:
  - concepts/index
  - concepts/what-is-freemocap
  - concepts/calibration
  - concepts/triangulation
justified_by:
  - "[[mission-and-open-science]]"
sources:
  - kind: local-repo
    title: "FreeMoCap University — curriculum-map.md (55 modules across 1000/2000/3000 levels)"
---

# FreeMoCap Learning Path & Curriculum Map

When teaching students or guiding newcomers through FreeMoCap, follow this progressive 3-level curriculum structure adapted from FreeMoCap University:

## Level 1000 — Foundations (Everyone Starts Here)
1. **1000 — What is (Free) MoCap?** Markerless vs. marker-based motion capture and why FreeMoCap exists (`concepts/what-is-freemocap`).
2. **1001 — Single-Camera 2D Tracking:** How a single camera estimates 2D pixel keypoints and why one camera cannot resolve 3D depth alone (`concepts/tracking`).
3. **1002 — Camera Calibration:** Solving camera intrinsics and extrinsics with a rigid ChArUco board (`concepts/calibration`).
4. **1003 — Multi-Camera Synchronized Capture & Triangulation:** Combining 2D observations from calibrated cameras into 3D points (`concepts/cameras-and-sync`, `concepts/triangulation`).
5. **1004 — Data Output & Blender:** Reading Parquet/CSV/NPZ outputs and visualizing skeletons in Blender (`concepts/data-model`).

## Level 2000 — Optimization & Troubleshooting
- **2001–2003:** Capture environment lighting, matte rigid ChArUco boards, overlapping camera geometry (no orphan cameras), minimizing reprojection error, and diagnosing synchronization drift.
- **2004–2005:** Coordinate frames (`concepts/coordinate-systems`), filtering cutoffs, anatomical models, and clean Blender exports.

## Level 3000 — Specialization Tracks
- **3100 Technology Track:** Deep dives into the polyrepo pantheon (`repo/skellycam`, `repo/skellytracker`, `repo/skellyforge`, `repo/skellyblender`, `repo/freemocap`).
- **3200 Science Track:** SI measurement, epistemology, kinematics, center of mass (COM), base of support (BOS), gait, jumping, and perceptuomotor neuroscience (`concept/natural-movement-neuroscience`, HMN25 lectures).
- **3300 Art Track:** Mocap cleanup, character rigging, retargeting, and game engine / VMC workflows.
