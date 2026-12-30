---
id: source/2025-2026-v2-engineering-livestreams
title: Source — 2025–2026 FreeMoCap v2 & SkellyCam 2.0 Engineering Livestreams
type: source
audience: [developer, ai]
repos: [freemocap, skellycam, skellytracker, skellyforge]
provenance: distilled-from-video
status: active
tags: [soul/source, era/v2-2025-2026, status/active]
era: v2-2025-2026
summary: Master source index for all 8 Stratum B engineering deep-dives (Feb 2025 – Oct 2026) covering SkellyCam 2.0, shared-memory ring buffers, React/Electron UI planning, typed data-flow graphs, Parquet SSOT, and the Whiteboard Defense.
related:
  - "[[skellycam-capture-and-sync]]"
  - "[[truth-preserving-pipeline-and-ui]]"
  - "[[self-describing-transport]]"
  - "[[thin-core-standalone-subskellies]]"
sources:
  - kind: youtube
    title: "SkellyCam v2.0 - Proof of concept achieved! (2025-02-25)"
    url: "https://www.youtube.com/watch?v=dKnQUlS2J0g"
    timestamp: "00:00:02"
  - kind: youtube
    title: "[2025-08-07 - Livestream] Project check-in, Treadmill data exploration, SkellyCam 2.0"
    url: "https://www.youtube.com/watch?v=GZl0apGwnxY"
    timestamp: "01:30:29"
  - kind: youtube
    title: "[Livestream 2025-08-14] - SkellyCam 2.0 Deep Dive"
    url: "https://www.youtube.com/watch?v=UQFn6wpkUSE"
    timestamp: "01:58:32"
  - kind: youtube
    title: "[Raw Livestream] 2026-30-03 - FreeMoCap/SkellyCam Dev Update"
    url: "https://www.youtube.com/watch?v=sW4YLRE5aTA"
    timestamp: "00:34:50"
  - kind: youtube
    title: "2026-03-31 FreeMoCap UI dev planning"
    url: "https://www.youtube.com/watch?v=Pk2EJZtMzyM"
    timestamp: "00:01:16"
  - kind: youtube
    title: "[Livestream] 2026-05-16 - FreeMoCap v2 Update"
    url: "https://www.youtube.com/watch?v=STdTP3u3E28"
    timestamp: "00:28:05"
  - kind: youtube
    title: "FreeMoCap Dev Update - 2026-10-15"
    url: "https://www.youtube.com/watch?v=kkj2Ba7TcHY"
    timestamp: "00:02:02"
---

# Source Index: 2025–2026 v2 & SkellyCam 2.0 Engineering Livestreams

- **`dKnQUlS2J0g` (2025-02-25 — SkellyCam v2.0 PoC):** React/Electron + FastAPI/Uvicorn decoupling (`00:00:02`), Nuitka vs. PyInstaller AV false positives (`00:06:13`), HTTP/WebSocket neutrality avoiding Electron lock-in (`00:18:57`), `tree-kill` zombie process cleanup (`00:23:10`).
- **`GZl0apGwnxY` (2025-08-07 — Treadmill & SkellyCam 2.0):** Polyrepo boundaries (`01:30:29`), why v1 RAM buffering caused memory leaks (`02:08:42`), ChArUco ground-plane alignment (`00:35:20`), gap-fill/Butterworth/rigidification (`00:53:27`), truth-preserving epipolar math (`02:37:47`).
- **`UQFn6wpkUSE` (2025-08-14 — SkellyCam 2.0 Deep Dive):** Synchronous `perf_counter_ns` timestamps (`00:59:51`), MJPG + manual low exposure (`01:12:06`), `grab()` vs `retrieve()` (`01:58:32`), shared-memory ring buffers vs. multiprocessing queues (`02:05:13`), per-worker video writing (`02:09:30`), `align=True` NumPy record arrays vs. Pydantic hot-path overhead (`02:26:14`), `read-latest` self-limiting consumers (`02:37:43`), IMU vs. camera precision/accuracy duality (`03:00:52`).
- **`sW4YLRE5aTA` (2026-03-30 — Dev Update):** UI lag isolated from full-rate capture (`00:34:50`), plugin ecosystem over Core bloat (`01:03:25`), real-time feedback preventing >90% silent user walk-away (`01:43:45`), empirical measurement vs. aesthetic diffusion (`01:55:30`).
- **`Pk2EJZtMzyM` (2026-03-31 — UI Dev Planning):** Progressive disclosure Home view (`00:01:16`), backend frame-exact WebSocket playback vs. `<video>` 4–6 frame drift (`00:09:02`).
- **`STdTP3u3E28` (2026-05-16 — v2 Update):** SkellyCam vs. Core CRUD ownership (`00:28:05`), causal One-Euro vs. non-causal Butterworth (`00:32:24`), hard vs. soft camera-group sync (`00:57:22`), non-negotiable CPU-only path (`00:59:09`), showing real disk paths on the UI (`01:25:46`), `skellycam-rust` nanosecond MJPEG memcpy (`01:44:30`).
- **`kkj2Ba7TcHY` (2026-10-15 — Dev Update):** Whiteboard Defense (`00:02:02`), Qualisys ground-truth regression datasets (`00:04:27`), self-describing WebSockets (`00:10:31`), vectorizing AI-generated scalar loops (`00:14:50`), keypoint→landmark ontology (`00:21:28`), typed data-flow graph (`00:24:28`), USB ID permutation reprojection check (`00:28:41`), Parquet SSOT (`00:34:13`), Blender Extensions Marketplace dependency bundling (`00:35:25`).
