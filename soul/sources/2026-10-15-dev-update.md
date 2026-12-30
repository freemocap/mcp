---
id: source/2026-10-15-dev-update
title: Source — FreeMoCap Dev Update (2026-10-15)
type: source
audience: [developer, user, ai]
repos: [freemocap, skellycam, skellytracker, skellyforge, skellyblender]
provenance: distilled-from-video
status: active
tags: [soul/source, era/v2-2025-2026, status/active]
summary: 61-minute v2 engineering walkthrough covering the Whiteboard Defense for AI-assisted coding, self-describing transport messages, ChArUco overlap, vectorized arrays, and VMC/LSL streaming.
related:
  - "[[self-describing-transport]]"
  - "[[dense-arrays-and-reference-data]]"
  - "[[calibration-failure-and-quality]]"
  - "[[jon-matthis-and-origin-story]]"
sources:
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:00:00"
---

# Source Card: FreeMoCap Dev Update — 2026-10-15

- **Video:** `https://www.youtube.com/watch?v=kkj2Ba7TcHY` (61 min, Oct 15, 2026)

## Key Timestamped Chapters

- **`[00:01:25 – 00:02:45]`** AI-assisted development and **The Whiteboard Defense**: you may not read every line, but you must be able to explain every architectural layer and *why* on a whiteboard.
- **`[00:03:50]`** Reference dataset testing (`freemocap_test_data` / `freemocap_sample_data`) and folding in ground-truth Qualisys validation recordings.
- **`[00:09:54]`** **Fully self-describing messages** on the streaming WebSocket — why redundant metadata is preferred over stateful schema-then-samples protocols to prevent desynchronization.
- **`[00:13:45]`** Live ChArUco calibration walkthrough: overlapping camera views, avoiding orphan cameras, and why a clean 10-second wave beats chaotic footage.
- **`[00:14:50]`** Avoiding AI-introduced scalar per-frame Python loops in favor of vectorized columnized arrays.
- **`[00:17:12]`** Real-time oriented body segments enabling VMC (VTubing/VRM 1.0) and Lab Streaming Layer (LSL) streaming outputs.
