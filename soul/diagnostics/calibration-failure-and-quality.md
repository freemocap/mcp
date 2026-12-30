---
id: diagnostic/calibration-failure-and-quality
title: Diagnosing Calibration Failures and Evaluating Recording Quality
type: diagnostic
audience: [user, student, developer, ai]
repos: [freemocap, skellyforge, skellycam]
provenance: canonical
status: active
tags: [soul/diagnostic, era/v2-2025-2026, status/active]
summary: Practical checklist for diagnosing bad calibrations, evaluating reprojection error, avoiding orphan cameras, and checking recording health with FreeMoCap MCP tools.
troubleshoots:
  - concepts/calibration
  - repo/freemocap
  - repo/skellyforge
derived_from:
  - "[[2026-10-15-dev-update]]"
sources:
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15 (ChArUco calibration overlap walkthrough)"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:13:45"
---

# Diagnostic: Calibration Failures & Recording Quality

## First Steps (Always Inspect Actual Data Before Guessing)

1. Run `list_recordings()` and `inspect_recording(recording_id)` on the user's session.
2. Check `calibration.status` (`ok`, `missing`, `ambiguous`, `invalid`), `reprojection_error_px`, `n_observations_used`, `cameras`, `board`, and `warnings`.
3. Check `read_logs(min_level="WARNING")` for calibration solver warnings or camera frame drops.

## Evaluating `reprojection_error_px`

- **`<= 1.0 px` (`good`):** Strong calibration (reference `freemocap_test_data` achieves ~`0.35 px`).
- **`1.0 – 2.0 px` (`acceptable`):** Usable for exploratory or artistic work; check board flatness and lighting if research precision is needed.
- **`> 2.0 px` (`poor`):** Re-calibration strongly recommended before trusting 3D kinematics.

## Most Common Root Causes (and Fixes)

1. **Orphan cameras / insufficient overlap (`kkj2Ba7TcHY @ 00:13:45`):** Every camera must share overlapping views of the ChArUco board with at least one other camera so the rig forms one connected graph. Wave slowly for ~10–20 seconds showing the board cleanly to pairs/triples of cameras.
2. **Glossy or warped ChArUco board:** Paper taped loosely onto soft cardboard bends and breaks corner geometry; glossy lamination causes specular glare that breaks ArUco corner detection. Mount a matte print onto a rigid flat surface (foamboard, acrylic, or wood).
3. **Wrong board dimensions:** Verify `squares_x`, `squares_y`, and physical `square_length_mm` in the calibration TOML match the actual printed board measured with a ruler (printer "fit to page" scaling silently shrinks squares and corrupts metric scale!).
4. **Camera count mismatch or ambiguous TOMLs:** If `inspect_recording` flags a mismatch between synchronized video count and calibrated camera count, or multiple conflicting `.toml` files in the recording root, resolve the mismatch explicitly before triangulating.
5. **Camera moved after calibration:** Even a slight bump to one tripod invalidates extrinsics; re-record a quick calibration video whenever any camera moves.
