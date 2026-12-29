"""Unit tests for skellylogs discovery, parsing, and bounded filtering."""

from __future__ import annotations

import os
from pathlib import Path

from freemocap_mcp.logs import (
    format_latest_log_summary,
    list_log_files,
    parse_skellylogs_text,
    read_log_entries,
)
from freemocap_mcp.runtime import DefaultLocalRuntimeProvider

SAMPLE_SKELLYLOG = "\n".join(
    [
        "└>> Frame loop tick |  LOOP |  +0.001s |  freemocap.core.loop.step():12 |  2026-12-29T10:00:00.001 |  PID:100:MainProcess |  TID:1:MainThread",
        "└>> Initializing cameras |  TRACE |  +0.010s |  skellycam.core.manager.open():44 |  2026-12-29T10:00:00.011 |  PID:100:MainProcess |  TID:1:MainThread",
        "└>> POST /freemocap/start -> 200 |  API |  +0.050s |  freemocap.api.http.start():88 |  2026-12-29T10:00:00.061 |  \x1b[32mPID:100:MainProcess\x1b[0m |  \x1b[34mTID:2:Worker\x1b[0m",
        "└>> Calibration | score=0.42 px |  SUCCESS |  +0.120s |  skellyforge.calib.run():109 |  2026-12-29T10:00:00.181 |  PID:100:MainProcess |  TID:2:Worker",
        "└>> Camera 2 dropped 3 frames |  WARNING |  +0.200s |  skellycam.core.camera.read():75 |  2026-12-29T10:00:00.381 |  PID:100:MainProcess |  TID:3:Cam2",
        "└>> Failed to triangulate frame 14 |  ERROR |  +0.300s |  skellyforge.triangulate.solve():204 |  2026-12-29T10:00:00.681 |  PID:100:MainProcess |  TID:2:Worker",
        "Traceback (most recent call last):",
        '  File "triangulate.py", line 204, in solve',
        "ValueError: singular matrix",
    ]
)


def test_parse_skellylogs_custom_levels_pipes_ansi_and_tracebacks() -> None:
    entries = parse_skellylogs_text(SAMPLE_SKELLYLOG)
    assert len(entries) == 6
    assert [e.level for e in entries] == ["LOOP", "TRACE", "API", "SUCCESS", "WARNING", "ERROR"]
    assert entries[0].level_value == 3
    assert entries[2].process == "MainProcess"
    assert entries[2].tid == 2
    assert entries[3].message == "Calibration | score=0.42 px"
    assert "ValueError: singular matrix" in entries[5].message
    assert entries[5].source == "skellyforge.triangulate.solve():204"


def test_list_and_filter_logs_with_bounds_and_path_safety(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    older = log_dir / "log_2026-12-28T09_00_00ms000_gmt-5.log"
    newer = log_dir / "log_2026-12-29T10_00_00ms000_gmt-5.log"
    older.write_text("└>> Old boot |  INFO |  +0.001s |  app.boot():1 |  2026-12-28T09:00:00.000 |  PID:1:Main |  TID:1:Main\n", encoding="utf-8")
    newer.write_text(SAMPLE_SKELLYLOG, encoding="utf-8")
    os.utime(older, (1_700_000_000, 1_700_000_000))
    os.utime(newer, (1_700_000_500, 1_700_000_500))

    provider = DefaultLocalRuntimeProvider(log_dir=log_dir, active_log_file=newer, data_dir=tmp_path)
    files = list_log_files(provider)
    assert [f.filename for f in files] == [newer.name, older.name]
    assert files[0].is_active is True
    assert files[1].is_active is False

    api_and_above = read_log_entries(provider, min_level="API")
    assert [e.level for e in api_and_above.entries] == ["API", "WARNING", "ERROR"]
    assert api_and_above.level_counts["SUCCESS"] == 1

    success_only = read_log_entries(provider, level="SUCCESS")
    assert [e.level for e in success_only.entries] == ["SUCCESS"]

    cam_only = read_log_entries(provider, logger_contains="skellycam", query="dropped")
    assert len(cam_only.entries) == 1
    assert cam_only.entries[0].level == "WARNING"

    tailed = read_log_entries(provider, tail=2)
    assert tailed.truncated is True
    assert [e.level for e in tailed.entries] == ["WARNING", "ERROR"]

    escaped = read_log_entries(provider, filename="../outside.log")
    assert escaped.exists is False
    assert escaped.error is not None and "Invalid filename" in escaped.error


def test_latest_log_resource_summary(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_file = log_dir / "log_2026-12-29T10_00_00ms000_gmt-5.log"
    log_file.write_text(SAMPLE_SKELLYLOG, encoding="utf-8")

    provider = DefaultLocalRuntimeProvider(log_dir=log_dir, data_dir=tmp_path)
    summary = format_latest_log_summary(provider)
    assert log_file.name in summary
    assert "WARNING" in summary
    assert "Failed to triangulate frame 14" in summary
