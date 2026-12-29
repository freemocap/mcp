"""Read-only ~/freemocap_data recording and calibration inspection tools."""

from __future__ import annotations

import json
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from freemocap_mcp.runtime import FreeMoCapRuntimeProvider

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


class CalibrationCameraSummary(BaseModel):
    """Per-camera calibration parameters present in a calibration TOML."""

    camera_key: str
    name: str | None = None
    index: int | None = None
    size: list[int] | None = None
    has_intrinsics: bool = False
    has_extrinsics: bool = False


class CalibrationInspection(BaseModel):
    """Parsed calibration metadata and basic quality diagnostics."""

    status: Literal["missing", "ok", "ambiguous", "invalid"]
    selected_file: str | None = None
    candidate_files: list[str] = Field(default_factory=list)
    parse_error: str | None = None
    reprojection_error_px: float | None = None
    quality_assessment: Literal["unknown", "good", "acceptable", "poor"] = "unknown"
    solver_method: str | None = None
    solver_time_seconds: float | None = None
    n_observations_used: int | None = None
    n_observations_rejected: int | None = None
    aligned: bool | None = None
    board: dict[str, Any] | None = None
    cameras: list[CalibrationCameraSummary] = Field(default_factory=list)
    aligned_copy_count: int = 0


class RecordingSummary(BaseModel):
    """Lightweight directory entry returned by list_recordings."""

    recording_id: str
    modified_utc: str
    synchronized_video_count: int = 0
    has_calibration: bool = False
    has_parquet: bool = False
    has_recording_info: bool = False
    has_exports: bool = False
    has_blend: bool = False
    has_processing_lock: bool = False


class RecordingInspection(BaseModel):
    """Contract-aware inspection of a single FreeMoCap recording directory."""

    recording_id: str
    recordings_dir: str
    exists: bool
    error: str | None = None
    layout_notes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    has_processing_lock: bool = False
    synchronized_videos_dir: str | None = None
    synchronized_videos: list[str] = Field(default_factory=list)
    has_timestamps_dir: bool = False
    annotated_videos_dir: str | None = None
    annotated_videos: list[str] = Field(default_factory=list)
    recording_info_file: str | None = None
    recording_uuid: str | None = None
    processed_summary: dict[str, Any] | None = None
    parquet_files: list[str] = Field(default_factory=list)
    parquet_ambiguous: bool = False
    calibration: CalibrationInspection = Field(default_factory=lambda: CalibrationInspection(status="missing"))
    exports: dict[str, Any] = Field(default_factory=dict)
    blend_files: list[str] = Field(default_factory=list)
    recording_logs: list[str] = Field(default_factory=list)


def _list_videos(folder: Path) -> list[str]:
    if not folder.exists() or not folder.is_dir():
        return []
    return sorted(
        p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
    )


def _find_video_dir(recording_dir: Path, canonical_rel: Path, legacy_rel: Path) -> tuple[str | None, list[str]]:
    canonical = recording_dir / canonical_rel
    if canonical.exists() and canonical.is_dir():
        return canonical_rel.as_posix(), _list_videos(canonical)
    legacy = recording_dir / legacy_rel
    if legacy.exists() and legacy.is_dir():
        return legacy_rel.as_posix(), _list_videos(legacy)
    return None, []


def _find_calibration_candidates(recording_dir: Path, recording_id: str) -> tuple[Path | None, list[Path]]:
    """Resolve calibration TOML without guessing an arbitrary file on ambiguity."""
    canonical = recording_dir / f"{recording_id}_calibration.toml"
    compat = recording_dir / f"{recording_id}_camera_calibration.toml"
    all_tomls = sorted(p for p in recording_dir.iterdir() if p.is_file() and p.suffix.lower() == ".toml")

    named = [p for p in (canonical, compat) if p.exists() and p.is_file()]
    if len(named) == 1:
        return named[0], all_tomls
    if len(named) > 1:
        return None, all_tomls
    if len(all_tomls) == 1:
        return all_tomls[0], all_tomls
    return None, all_tomls


def _assess_reprojection_error(error_px: float | None) -> Literal["unknown", "good", "acceptable", "poor"]:
    if error_px is None:
        return "unknown"
    if error_px <= 1.0:
        return "good"
    if error_px <= 2.0:
        return "acceptable"
    return "poor"


def _inspect_calibration(recording_dir: Path, recording_id: str) -> CalibrationInspection:
    selected, candidates = _find_calibration_candidates(recording_dir, recording_id)
    candidate_names = [p.name for p in candidates]
    aligned_copies_dir = recording_dir / "exports" / "calibration_copies"
    aligned_copy_count = (
        len([p for p in aligned_copies_dir.iterdir() if p.is_file() and p.suffix.lower() == ".toml"])
        if aligned_copies_dir.exists() and aligned_copies_dir.is_dir()
        else 0
    )

    if not candidates:
        return CalibrationInspection(status="missing", aligned_copy_count=aligned_copy_count)
    if selected is None:
        return CalibrationInspection(
            status="ambiguous",
            candidate_files=candidate_names,
            aligned_copy_count=aligned_copy_count,
        )

    try:
        raw = tomllib.loads(selected.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return CalibrationInspection(
            status="invalid",
            selected_file=selected.name,
            candidate_files=candidate_names,
            parse_error=str(exc),
            aligned_copy_count=aligned_copy_count,
        )

    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    reproj_raw = metadata.get("reprojection_error_px")
    reproj = float(reproj_raw) if isinstance(reproj_raw, (int, float)) else None
    board = metadata.get("board") if isinstance(metadata.get("board"), dict) else None

    cameras: list[CalibrationCameraSummary] = []
    for key, value in raw.items():
        if key == "metadata" or not isinstance(value, dict):
            continue
        size_raw = value.get("size")
        size = [int(v) for v in size_raw] if isinstance(size_raw, list) and all(isinstance(v, (int, float)) for v in size_raw) else None
        cameras.append(
            CalibrationCameraSummary(
                camera_key=key,
                name=value.get("name") if isinstance(value.get("name"), str) else None,
                index=value.get("index") if isinstance(value.get("index"), int) else None,
                size=size,
                has_intrinsics=bool(value.get("matrix")) and "distortions" in value,
                has_extrinsics="rotation" in value and "translation" in value,
            )
        )

    return CalibrationInspection(
        status="ok",
        selected_file=selected.name,
        candidate_files=candidate_names,
        reprojection_error_px=reproj,
        quality_assessment=_assess_reprojection_error(reproj),
        solver_method=metadata.get("solver_method") if isinstance(metadata.get("solver_method"), str) else None,
        solver_time_seconds=(
            float(metadata["solver_time_seconds"])
            if isinstance(metadata.get("solver_time_seconds"), (int, float))
            else None
        ),
        n_observations_used=(
            int(metadata["n_observations_used"])
            if isinstance(metadata.get("n_observations_used"), int)
            else None
        ),
        n_observations_rejected=(
            int(metadata["n_observations_rejected"])
            if isinstance(metadata.get("n_observations_rejected"), int)
            else None
        ),
        aligned=metadata.get("aligned") if isinstance(metadata.get("aligned"), bool) else None,
        board=board,
        cameras=cameras,
        aligned_copy_count=aligned_copy_count,
    )


def _summarize_recording_info(recording_dir: Path, recording_id: str) -> tuple[str | None, str | None, dict[str, Any] | None, str | None]:
    candidates = [
        recording_dir / f"{recording_id}_recording_info.json",
        recording_dir / f"{recording_id}_info.json",
    ]
    target = next((p for p in candidates if p.exists() and p.is_file()), None)
    if target is None:
        return None, None, None, None

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return target.name, None, None, f"Failed to parse {target.name}: {exc}"

    if not isinstance(data, dict):
        return target.name, None, None, f"Unexpected JSON root in {target.name}"

    recording_uuid = data.get("recording_uuid") if isinstance(data.get("recording_uuid"), str) else None
    processed = data.get("processed")
    if not isinstance(processed, dict):
        return target.name, recording_uuid, None, None

    runs_raw = processed.get("runs") if isinstance(processed.get("runs"), dict) else {}
    compact_runs: dict[str, Any] = {}
    for run_id, run_data in runs_raw.items():
        if not isinstance(run_data, dict):
            continue
        sensor_groups_raw = run_data.get("sensor_groups") if isinstance(run_data.get("sensor_groups"), dict) else {}
        sensor_groups = {
            group_id: {
                "sample_count": group.get("sample_count"),
                "clock_description": group.get("clock_description"),
            }
            for group_id, group in sensor_groups_raw.items()
            if isinstance(group, dict)
        }
        ref_frames = run_data.get("reference_frames") if isinstance(run_data.get("reference_frames"), dict) else {}
        calibrated_world = ref_frames.get("calibrated_world") if isinstance(ref_frames.get("calibrated_world"), dict) else None
        world_summary = None
        if calibrated_world is not None:
            alignment = calibrated_world.get("alignment") if isinstance(calibrated_world.get("alignment"), dict) else {}
            world_summary = {
                "basis": calibrated_world.get("basis"),
                "units": calibrated_world.get("units"),
                "alignment_outcome": alignment.get("outcome"),
            }
        compact_runs[str(run_id)] = {
            "camera_count": len(run_data.get("cameras", [])) if isinstance(run_data.get("cameras"), list) else 0,
            "cameras": run_data.get("cameras") if isinstance(run_data.get("cameras"), list) else [],
            "sensor_groups": sensor_groups,
            "calibrated_world": world_summary,
        }

    summary = {
        "schema_version": processed.get("schema_version"),
        "parquet": processed.get("parquet"),
        "selected_run_id": processed.get("selected_run_id"),
        "run_ids": list(compact_runs.keys()),
        "runs": compact_runs,
    }
    return target.name, recording_uuid, summary, None


def _summarize_exports(recording_dir: Path) -> dict[str, Any]:
    exports_dir = recording_dir / "exports"
    if not exports_dir.exists() or not exports_dir.is_dir():
        return {"present": False}

    csv_dir = exports_dir / "csv"
    npy_dir = exports_dir / "npy"
    models_dir = exports_dir / "3d_models"
    retained_runs = sorted(
        p.name for p in exports_dir.iterdir() if p.is_dir() and p.name.startswith("run-")
    )
    npz_files = sorted(p.name for p in exports_dir.iterdir() if p.is_file() and p.suffix.lower() == ".npz")
    csv_files = sorted(p.name for p in csv_dir.iterdir() if p.is_file() and p.suffix.lower() == ".csv") if csv_dir.is_dir() else []
    npy_count = len([p for p in npy_dir.iterdir() if p.is_file() and p.suffix.lower() == ".npy"]) if npy_dir.is_dir() else 0
    model_files = sorted(p.name for p in models_dir.iterdir() if p.is_file()) if models_dir.is_dir() else []

    return {
        "present": True,
        "npz_files": npz_files,
        "csv_files": csv_files,
        "npy_file_count": npy_count,
        "model_files": model_files,
        "retained_run_folders": retained_runs,
    }


def list_recordings(provider: FreeMoCapRuntimeProvider, *, limit: int = 50) -> list[RecordingSummary]:
    """List recordings in provider.get_recordings_dir(), newest first (strictly read-only)."""
    recordings_dir = provider.get_recordings_dir()
    if not recordings_dir.exists() or not recordings_dir.is_dir():
        return []

    bounded_limit = max(1, min(limit, 200))
    folders = [p for p in recordings_dir.iterdir() if p.is_dir() and not p.name.startswith(".")]
    folders.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)

    summaries: list[RecordingSummary] = []
    for folder in folders[:bounded_limit]:
        recording_id = folder.name
        _, sync_videos = _find_video_dir(folder, Path("videos") / "synchronized", Path("synchronized_videos"))
        _, calib_candidates = _find_calibration_candidates(folder, recording_id)
        parquets = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".parquet"]
        has_info = (folder / f"{recording_id}_recording_info.json").is_file() or (
            folder / f"{recording_id}_info.json"
        ).is_file()
        has_blend = any(p.is_file() and p.suffix.lower() == ".blend" for p in folder.iterdir())
        summaries.append(
            RecordingSummary(
                recording_id=recording_id,
                modified_utc=datetime.fromtimestamp(folder.stat().st_mtime, tz=UTC).isoformat(),
                synchronized_video_count=len(sync_videos),
                has_calibration=bool(calib_candidates),
                has_parquet=bool(parquets),
                has_recording_info=has_info,
                has_exports=(folder / "exports").is_dir(),
                has_blend=has_blend,
                has_processing_lock=(folder / ".processing.lock").exists(),
            )
        )
    return summaries


def inspect_recording(provider: FreeMoCapRuntimeProvider, recording_id: str) -> RecordingInspection:
    """Inspect a recording's folder structure, calibration health, and processed outputs."""
    recordings_dir = provider.get_recordings_dir()
    if not recording_id or Path(recording_id).is_absolute() or "/" in recording_id or "\\" in recording_id or ".." in recording_id:
        return RecordingInspection(
            recording_id=recording_id,
            recordings_dir=str(recordings_dir),
            exists=False,
            error="Invalid recording_id: specify a bare folder name from list_recordings().",
        )

    if not recordings_dir.exists() or not recordings_dir.is_dir():
        return RecordingInspection(
            recording_id=recording_id,
            recordings_dir=str(recordings_dir),
            exists=False,
            error=f"Recordings directory does not exist: {recordings_dir}",
        )

    target = (recordings_dir / recording_id).resolve()
    if target.parent != recordings_dir.resolve():
        return RecordingInspection(
            recording_id=recording_id,
            recordings_dir=str(recordings_dir),
            exists=False,
            error="Invalid recording_id: path escapes the configured recordings directory.",
        )

    if not target.exists() or not target.is_dir():
        return RecordingInspection(
            recording_id=recording_id,
            recordings_dir=str(recordings_dir),
            exists=False,
            error=f"Recording folder not found: {recording_id}",
        )

    layout_notes: list[str] = []
    warnings: list[str] = []

    sync_dir, sync_videos = _find_video_dir(target, Path("videos") / "synchronized", Path("synchronized_videos"))
    if sync_dir == "synchronized_videos":
        layout_notes.append("Using compatibility synchronized_videos/ location (canonical is videos/synchronized/).")
    elif sync_dir is None:
        warnings.append("No synchronized video folder found (expected videos/synchronized/ or synchronized_videos/).")
    elif not sync_videos:
        warnings.append(f"Synchronized video folder `{sync_dir}` contains no video files.")

    has_timestamps = (
        (target / "videos" / "synchronized" / "timestamps").is_dir()
        or (target / "synchronized_videos" / "timestamps").is_dir()
        or (target / "timestamps").is_dir()
    )

    annot_dir, annot_videos = _find_video_dir(target, Path("videos") / "annotated", Path("annotated_videos"))
    if annot_dir == "annotated_videos":
        layout_notes.append("Using compatibility annotated_videos/ location (canonical is videos/annotated/).")

    info_file, recording_uuid, processed_summary, info_error = _summarize_recording_info(target, recording_id)
    if info_error is not None:
        warnings.append(info_error)

    parquets = sorted(p.name for p in target.iterdir() if p.is_file() and p.suffix.lower() == ".parquet")
    canonical_parquet = f"{recording_id}_data.parquet"
    parquet_ambiguous = len(parquets) > 1 and canonical_parquet not in parquets
    if parquet_ambiguous:
        warnings.append(f"Multiple root Parquet files found without canonical `{canonical_parquet}`: {parquets}")

    calibration = _inspect_calibration(target, recording_id)
    if calibration.status == "missing":
        warnings.append("No calibration TOML found; 3D triangulation requires camera calibration.")
    elif calibration.status == "ambiguous":
        warnings.append(
            f"Multiple calibration TOML candidates found ({calibration.candidate_files}); explicit selection required."
        )
    elif calibration.status == "invalid":
        warnings.append(f"Calibration TOML `{calibration.selected_file}` failed to parse: {calibration.parse_error}")
    else:
        if calibration.selected_file == f"{recording_id}_camera_calibration.toml":
            layout_notes.append(
                "Using compatibility <id>_camera_calibration.toml filename (canonical is <id>_calibration.toml)."
            )
        if len(calibration.cameras) < 2:
            warnings.append(
                f"Calibration contains {len(calibration.cameras)} camera(s); 3D triangulation requires at least 2."
            )
        if sync_videos and calibration.cameras and len(sync_videos) != len(calibration.cameras):
            warnings.append(
                f"Camera count mismatch: {len(sync_videos)} synchronized video(s) vs. {len(calibration.cameras)} calibrated camera(s)."
            )
        if calibration.quality_assessment == "poor":
            warnings.append(
                f"High calibration reprojection error ({calibration.reprojection_error_px:.3f} px > 2.0 px); re-calibration recommended."
            )
        elif calibration.quality_assessment == "acceptable":
            warnings.append(
                f"Moderate calibration reprojection error ({calibration.reprojection_error_px:.3f} px; target <= 1.0 px)."
            )
        if calibration.n_observations_used == 0:
            warnings.append("Calibration reports 0 observations used.")

    has_lock = (target / ".processing.lock").exists()
    if has_lock:
        warnings.append("`.processing.lock` is present; a processing run may be active or interrupted.")

    blend_files = sorted(p.name for p in target.iterdir() if p.is_file() and p.suffix.lower() == ".blend")
    rec_logs_dir = target / "logs"
    recording_logs = (
        sorted(p.name for p in rec_logs_dir.iterdir() if p.is_file())
        if rec_logs_dir.exists() and rec_logs_dir.is_dir()
        else []
    )

    return RecordingInspection(
        recording_id=recording_id,
        recordings_dir=str(recordings_dir),
        exists=True,
        layout_notes=layout_notes,
        warnings=warnings,
        has_processing_lock=has_lock,
        synchronized_videos_dir=sync_dir,
        synchronized_videos=sync_videos,
        has_timestamps_dir=has_timestamps,
        annotated_videos_dir=annot_dir,
        annotated_videos=annot_videos,
        recording_info_file=info_file,
        recording_uuid=recording_uuid,
        processed_summary=processed_summary,
        parquet_files=parquets,
        parquet_ambiguous=parquet_ambiguous,
        calibration=calibration,
        exports=_summarize_exports(target),
        blend_files=blend_files,
        recording_logs=recording_logs,
    )


def register_recording_tools(mcp: FastMCP, provider: FreeMoCapRuntimeProvider) -> None:
    """Register read-only ~/freemocap_data recording and calibration inspection tools."""

    @mcp.tool(name="list_recordings")
    def list_recordings_tool(limit: int = 50) -> dict[str, Any]:
        """List FreeMoCap recordings under the configured recordings folder (newest first)."""
        items = list_recordings(provider, limit=limit)
        return {
            "recordings_dir": str(provider.get_recordings_dir()),
            "count": len(items),
            "recordings": [item.model_dump() for item in items],
        }

    @mcp.tool(name="inspect_recording")
    def inspect_recording_tool(recording_id: str) -> dict[str, Any]:
        """Inspect a FreeMoCap recording's folder structure, calibration metrics, and outputs."""
        return inspect_recording(provider, recording_id).model_dump()
