---
id: concept/validation-and-scientific-rigor
title: Scientific Validation, Accuracy, and Honest Limits
type: concept
audience: [student, user, developer]
repos: [freemocap, skellyforge]
provenance: canonical
status: active
summary: What FreeMoCap has been empirically validated against (Qualisys marker-based mocap for gait and functional posture), dominant error sources, and how to evaluate recording quality honestly.
explains:
  - concepts/accuracy-and-limits
  - concepts/calibration
justified_by:
  - philosophy/mission-and-open-science
sources:
  - kind: dissertation
    title: "Validation dissertation of the FreeMoCap markerless system for motion analysis — Aaron T. Cherian"
    url: "https://hdl.handle.net/2047/D20859645"
  - kind: youtube
    title: "Validation dissertation of the FreeMoCap markerless system for motion analysis | Cherian, Aaron T."
    url: "https://www.youtube.com/watch?v=qCC9H3csFxk"
---

# Scientific Validation, Accuracy, and Honest Limits

FreeMoCap aims to be metrologically honest: never claim millimeter perfection when a recording's geometry, lighting, or 2D detector does not support it.

## Ground-Truth Validation

- FreeMoCap has been empirically validated against a gold-standard optical marker-based motion capture system (**Qualisys**) in **Aaron T. Cherian's dissertation** (*"Validation dissertation of the FreeMoCap markerless system for motion analysis"*, `https://hdl.handle.net/2047/D20859645`, video `qCC9H3csFxk`).
- That validation demonstrated clinically meaningful full-body kinematic measurements for **gait analysis** and **functional posture assessment** using ordinary synchronized cameras.
- Comparing pipeline changes against real ground-truth recordings (treadmill walking, standing posture, and the canonical `freemocap_test_data` / `freemocap_sample_data` reference recordings) is how FreeMoCap checks whether a refactor actually improved measurement fidelity.

## Dominant Sources of 3D Error

When helping a user or researcher evaluate whether their mocap data is usable, inspect errors in this causal order:

1. **Calibration geometry (`reprojection_error_px`):** Poor board flatness, glare, wrong board dimensions (`squares_x`, `squares_y`, `square_length_mm`), or cameras lacking overlapping views poison every 3D point downstream.
2. **Camera synchronization:** Unsynced frames turn fast movement into phantom 3D triangulation error because cameras observe the limb at different moments in time.
3. **2D detector accuracy & occlusion:** Motion blur, dark clothing against dark backgrounds, low resolution, or single-camera visibility cause jitter or dropped keypoints.
4. **Filtering & kinematic model assumptions:** Low-pass filter cutoffs must match the sampling rate and movement bandwidth (e.g. slow 6 fps test data vs. 30+ fps human gait/jumping).
