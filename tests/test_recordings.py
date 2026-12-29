"""Unit and reference-recording tests for recording and calibration inspection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from freemocap_mcp.recordings import inspect_recording, list_recordings
from freemocap_mcp.runtime import DefaultLocalRuntimeProvider

REFERENCE_RECORDINGS_DIR = Path.home() / "freemocap_data" / "recordings"
REFERENCE_TEST_DATA = REFERENCE_RECORDINGS_DIR / "freemocap_test_data"


def _write_calibration_toml(path: Path, *, reproj_px: float = 0.45, camera_count: int = 2) -> None:
    lines = [
        "[metadata]",
        f"reprojection_error_px = {reproj_px}",
        "solver_method = 'anipose'",
        "solver_time_seconds = 1.25",
        "n_observations_used = 400",
        "n_observations_rejected = 4",
        "aligned = true",
        "",
        "[metadata.board]",
        "squares_x = 7",
        "squares_y = 5",
        "square_length_mm = 58.0",
    ]
    for idx in range(camera_count):
        lines.extend(
            [
                "",
                f'["cam_{idx}"]',
                f'name = "cam_{idx}"',
                f"index = {idx}",
                "size = [720, 1280]",
                "matrix = [[800.0, 0.0, 360.0], [0.0, 800.0, 640.0], [0.0, 0.0, 1.0]]",
                "distortions = [0.0, 0.0, 0.0, 0.0, 0.0]",
                "rotation = [0.0, 0.0, 0.0]",
                "translation = [0.0, 0.0, 0.0]",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_canonical_recording_inspection_and_listing(tmp_path: Path) -> None:
    rec_root = tmp_path / "recordings"
    rec = rec_root / "session_canonical"
    (rec / "videos" / "synchronized" / "timestamps").mkdir(parents=True)
    (rec / "videos" / "synchronized" / "cam_0.mp4").write_bytes(b"mp4")
    (rec / "videos" / "synchronized" / "cam_1.mp4").write_bytes(b"mp4")
    (rec / "session_canonical_data.parquet").write_bytes(b"PAR1")
    (rec / "exports" / "csv").mkdir(parents=True)
    (rec / "exports" / "csv" / "session_canonical.tall.csv").write_text("a,b\n", encoding="utf-8")
    (rec / "exports" / "session_canonical.npz").write_bytes(b"PK")
    _write_calibration_toml(rec / "session_canonical_calibration.toml", reproj_px=0.52, camera_count=2)
    (rec / "session_canonical_recording_info.json").write_text(
        json.dumps(
            {
                "recording_uuid": "11111111-2222-3333-4444-555555555555",
                "processed": {
                    "schema_version": 1,
                    "selected_run_id": 0,
                    "parquet": "session_canonical_data.parquet",
                    "runs": {
                        "0": {
                            "cameras": ["cam_0.mp4", "cam_1.mp4"],
                            "sensor_groups": {"camera_group:abc": {"sample_count": 120}},
                            "reference_frames": {
                                "calibrated_world": {
                                    "basis": "blender_x_right_y_forward_z_up",
                                    "units": "mm",
                                    "alignment": {"outcome": "foot_support"},
                                }
                            },
                        }
                    },
                },
            }
        ),
        encoding="utf-8",
    )

    provider = DefaultLocalRuntimeProvider(data_dir=tmp_path, recordings_dir=rec_root)
    listed = list_recordings(provider)
    assert len(listed) == 1
    assert listed[0].recording_id == "session_canonical"
    assert listed[0].synchronized_video_count == 2
    assert listed[0].has_calibration is True
    assert listed[0].has_parquet is True
    assert listed[0].has_exports is True

    result = inspect_recording(provider, "session_canonical")
    assert result.exists is True
    assert result.warnings == []
    assert result.synchronized_videos_dir == "videos/synchronized"
    assert result.has_timestamps_dir is True
    assert result.recording_uuid == "11111111-2222-3333-4444-555555555555"
    assert result.calibration.status == "ok"
    assert result.calibration.quality_assessment == "good"
    assert len(result.calibration.cameras) == 2
    assert result.processed_summary is not None
    assert result.processed_summary["runs"]["0"]["sensor_groups"]["camera_group:abc"]["sample_count"] == 120
    assert result.exports["csv_files"] == ["session_canonical.tall.csv"]


def test_ambiguous_calibration_poor_quality_mismatch_and_path_traversal(tmp_path: Path) -> None:
    rec_root = tmp_path / "recordings"

    ambig = rec_root / "session_ambig"
    (ambig / "synchronized_videos").mkdir(parents=True)
    (ambig / "synchronized_videos" / "cam_0.mp4").write_bytes(b"mp4")
    _write_calibration_toml(ambig / "session_ambig_calibration.toml")
    _write_calibration_toml(ambig / "session_ambig_camera_calibration.toml")
    (ambig / ".processing.lock").write_text("locked", encoding="utf-8")

    poor = rec_root / "session_poor"
    (poor / "videos" / "synchronized").mkdir(parents=True)
    (poor / "videos" / "synchronized" / "cam_0.mp4").write_bytes(b"mp4")
    (poor / "videos" / "synchronized" / "cam_1.mp4").write_bytes(b"mp4")
    (poor / "videos" / "synchronized" / "cam_2.mp4").write_bytes(b"mp4")
    _write_calibration_toml(poor / "session_poor_calibration.toml", reproj_px=3.75, camera_count=2)

    provider = DefaultLocalRuntimeProvider(data_dir=tmp_path, recordings_dir=rec_root)

    ambig_res = inspect_recording(provider, "session_ambig")
    assert ambig_res.calibration.status == "ambiguous"
    assert ambig_res.has_processing_lock is True
    assert any("Multiple calibration TOML candidates" in w for w in ambig_res.warnings)

    poor_res = inspect_recording(provider, "session_poor")
    assert poor_res.calibration.status == "ok"
    assert poor_res.calibration.quality_assessment == "poor"
    assert any("High calibration reprojection error" in w for w in poor_res.warnings)
    assert any("Camera count mismatch" in w for w in poor_res.warnings)

    escaped = inspect_recording(provider, "../outside")
    assert escaped.exists is False
    assert escaped.error is not None and "Invalid recording_id" in escaped.error


@pytest.mark.skipif(not REFERENCE_TEST_DATA.is_dir(), reason="freemocap_test_data not present locally")
def test_inspect_reference_freemocap_test_data() -> None:
    provider = DefaultLocalRuntimeProvider(recordings_dir=REFERENCE_RECORDINGS_DIR)
    result = inspect_recording(provider, "freemocap_test_data")

    assert result.exists is True
    assert len(result.synchronized_videos) == 3
    assert result.calibration.status == "ok"
    assert result.calibration.selected_file == "freemocap_test_data_camera_calibration.toml"
    assert result.calibration.reprojection_error_px is not None
    assert result.calibration.reprojection_error_px < 1.0
    assert result.calibration.quality_assessment == "good"
    assert len(result.calibration.cameras) == 3
    assert result.calibration.board is not None
    assert result.calibration.board["squares_x"] == 7
    assert result.calibration.board["squares_y"] == 5
    assert "freemocap_test_data_data.parquet" in result.parquet_files
    assert result.processed_summary is not None
    assert result.processed_summary["selected_run_id"] == 0
    assert result.exports["present"] is True
    assert result.warnings == []
