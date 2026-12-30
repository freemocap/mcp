---
id: diagnostic/logs-and-session-triage
title: Reading skellylogs and Triaging FreeMoCap Crashes or Stall Issues
type: diagnostic
audience: [user, developer, ai]
repos: [freemocap, skellylogs, skellycam]
provenance: canonical
status: active
tags: [soul/diagnostic, era/v2-2025-2026, status/active]
summary: How to locate FreeMoCap skellylogs files, interpret custom log levels (LOOP, TRACE, SUCCESS, API), and triage crashes, camera issues, GPU fallback, or stuck locks systematically.
troubleshoots:
  - repo/skellylogs
  - repo/freemocap
  - repo/skellycam
sources:
  - kind: repo-doc
    title: "repos/utils/skellylogs/README.md"
  - kind: repo-doc
    title: "repos/freemocap/freemocap/system/default_paths.py"
---

# Diagnostic: Reading `skellylogs` & Session Triage

## Where Logs Live

- **FreeMoCap app default:** `~/freemocap_data/logs_info_and_settings/logs/log_<iso8601>.log` (overridden by `FREEMOCAP_BASE_FOLDER` when set by the Electron shell).
- **Standalone `skellylogs` default:** `~/skellylogs_data/logs/` (overridden by `SKELLYLOGS_LOG_DIR`).

## Interpreting `skellylogs` Custom Levels

| Level | Value | Meaning |
| --- | --- | --- |
| `LOOP` | 3 | Per-frame hot-loop debug trace (noisy; filter out first) |
| `TRACE` | 5 | Deep step-by-step tracing |
| `DEBUG` | 10 | Developer diagnostics |
| `INFO` | 20 | Normal lifecycle & system info (includes OS/CPU/RAM/GPU/ONNX startup block!) |
| `SUCCESS` | 22 | Major milestone succeeded (server boot, calibration, export) |
| `API` | 25 | HTTP/WebSocket request & route registration events |
| `WARNING` | 30 | Recoverable anomaly (frame drops, fallback, missing optional file) |
| `ERROR` / `CRITICAL` | 40–50 | Failure with attached Python traceback |

## Triage Sequence for Agents

1. Call `get_server_health()` to confirm server version, mode (`attached` vs `standalone`), active tasks, and paths.
2. Read `freemocap://logs/latest` or call `read_logs(min_level="WARNING", tail=60)` to get actual errors before asking the user to reinstall or guess.
3. Inspect the startup `System info:` block (`read_logs(query="ONNX Runtime")`) to check GPU detection and whether `CUDAExecutionProvider` / `TensorrtExecutionProvider` or CPU fallback is active.
4. If a recording refuses to reprocess, run `inspect_recording(recording_id)` and check `has_processing_lock` (`.processing.lock` left behind by an interrupted run).
5. **Never advise deleting recordings or reinstalling blindly** before identifying the concrete error signature in the log.
