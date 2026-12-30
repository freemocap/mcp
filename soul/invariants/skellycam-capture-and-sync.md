---
id: invariant/skellycam-capture-and-sync
title: SkellyCam 2.0 Capture Loop, Shared Memory & Timestamp Sync Invariants
type: invariant
audience: [developer, ai]
repos: [skellycam, freemocap]
provenance: distilled-from-video
status: active
tags: [soul/invariant, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Never drop recorded frames for UI/tracking lag, never pickle images over multiprocessing queues or validate hot frames with Pydantic, always write video per camera worker, and log synchronous perf_counter_ns timestamps.
governs:
  - repo/skellycam
  - repo/freemocap
justified_by:
  - "[[commodity-hardware-and-v2-evolution]]"
  - "[[mission-and-open-science]]"
derived_from:
  - "[[2025-2026-v2-engineering-livestreams]]"
sources:
  - kind: youtube
    title: "[Livestream 2025-08-14] - SkellyCam 2.0 Deep Dive"
    url: "https://www.youtube.com/watch?v=UQFn6wpkUSE"
    timestamp: "01:58:32"
  - kind: youtube
    title: "[Livestream 2025-08-14] - Read-Latest Ring Buffers"
    url: "https://www.youtube.com/watch?v=UQFn6wpkUSE"
    timestamp: "02:37:43"
  - kind: youtube
    title: "[Livestream] 2026-05-16 - FreeMoCap v2 Update (skellycam-rust)"
    url: "https://www.youtube.com/watch?v=STdTP3u3E28"
    timestamp: "01:44:30"
  - kind: youtube
    title: "SkellyCam v2.0 - Proof of concept achieved!"
    url: "https://www.youtube.com/watch?v=dKnQUlS2J0g"
    timestamp: "00:18:57"
---

# SkellyCam 2.0 Capture Loop, Shared Memory & Sync Invariants

FreeMoCap v1 buffered video frames in RAM to avoid disk-write stalls (creating a built-in memory leak on long sessions) and synchronized independent camera threads post hoc (~15 ms half-frame jitter, `GZl0apGwnxY @ 01:36:34`, `02:08:42`). SkellyCam 2.0 enforces five non-negotiable capture invariants to eliminate both failure modes:

1. **Protect full-rate recording above real-time visualization (`UQFn6wpkUSE @ 02:17:26`, `02:37:43`):**
   - Each camera runs in its own daemon worker process separating non-blocking `grab()` from CPU-intensive `retrieve()`, and writes its own video directly to disk (eliminating the `O(N)` centralized-recorder bottleneck, `UQFn6wpkUSE @ 02:09:30`).
   - Downstream real-time tracking and UI preview consumers MUST use **`read-latest`** semantics on shared-memory ring buffers so downstream CPU/GPU load self-limits gracefully without ever stalling capture or dropping recorded frames.
2. **Zero-pickle shared memory on hot frame paths (`UQFn6wpkUSE @ 02:05:13`, `02:26:14`):**
   - Use ROS2-inspired pub/sub for control messages, and contiguous `align=True` NumPy record arrays in shared memory for pixel/metadata packets. Never push raw image frames through Python `multiprocessing.Queue` or construct Pydantic models per frame on the hot capture loop.
   - In `skellycam-rust` (PyO3 + OpenPNP Capture), copy raw MJPEG byte frames in nanoseconds without decoding bitmaps in the hot loop (`STdTP3u3E28 @ 01:44:30`).
3. **Measured synchronous lifecycle timestamps (`UQFn6wpkUSE @ 00:59:51`):**
   - Commodity USB cameras routinely omit or fabricate hardware timestamps. Always record synchronous `time.perf_counter_ns()` timestamps across grab, retrieve, shared-memory copy, and disk write (~260–570 µs median inter-camera grab sync).
   - Hard-synchronize fixed mocap cameras within a camera group, and soft-synchronize heterogeneous groups (e.g., face/eye trackers) by matching real-world time slices (`STdTP3u3E28 @ 00:57:22`).
4. **Standard HTTP/WebSocket transport & clean process-tree shutdown (`dKnQUlS2J0g @ 00:18:57`, `00:23:10`):**
   - Communicate between desktop UI and Python/FastAPI backend via plain HTTP/WebSockets—never Electron-only IPC—and terminate child camera workers deterministically via process-tree killing against logged top-level PIDs to prevent zombie camera locks.
5. **Hardware & packaging guardrails (`UQFn6wpkUSE @ 01:12:06`, `dKnQUlS2J0g @ 00:06:13`):**
   - Prefer MJPG with manual low exposure (auto-exposure causes motion blur; note macOS AVFoundation forces auto-exposure), keep webcams on dedicated host USB ports, and compile standalone bundles with Nuitka rather than PyInstaller to avoid antivirus false positives.
