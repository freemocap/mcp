"""Local GPU/CPU faster-whisper transcription pass for uncaptioned YouTube videos."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from freemocap_mcp.ingest.youtube import _format_hms, _write_transcript_markdown, find_yt_dlp

FREEMOCAP_WHISPER_VOCABULARY = (
    "FreeMoCap, SkellyCam, SkellyTracker, SkellyForge, SkellyBlender, SkellyLogs, SkellyPings, "
    "SkellySync, SkellyDocs, SkellyBot, ChArUco, ArUco, Anipose, Qualisys, MediaPipe, RTMPose, "
    "RTMW, OpenPose, OpenCV, ONNX Runtime, Parquet, CBOR, Blender, VMC, VRM, Lab Streaming Layer, "
    "Jonathan Matthis, Aaron Cherian, Northeastern University, NSF POSE, perceptuomotor neuroscience."
)

# Short silent/demo titles that carry no narration; skip unless explicitly requested by video_id.
_LIKELY_SILENT_TITLE_TOKENS = (
    "flowsim",
    "laserskeleton",
    "flowvec",
    "gaze and gait",
    "visual control of",
    "mustela nigripes",
    "axolotl",
    "treadmill running",
    "overwatch",
    "making coffee",
    "demovidreel",
    "samplevideo",
    "dag medium",
    "dronefoetrack",
    "clips (reverse chronological",
)


def _register_nvidia_dll_dirs() -> None:
    """Expose pip-installed nvidia-cublas / nvidia-cudnn DLLs to ctranslate2 on Windows."""
    if sys.platform != "win32":
        return
    site_packages = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if not site_packages.is_dir():
        return
    for dll_dir in site_packages.glob("*/bin"):
        if dll_dir.is_dir():
            os.add_dll_directory(str(dll_dir))
            os.environ["PATH"] = f"{dll_dir};{os.environ.get('PATH', '')}"


def select_spoken_uncaptioned_videos(
    manifest: dict[str, Any],
    *,
    video_ids: list[str] | None = None,
    min_duration_seconds: float = 50.0,
) -> list[dict[str, Any]]:
    """Select uncaptioned spoken videos from manifest.json (skipping private/silent visual clips)."""
    videos = manifest.get("videos") or {}
    if video_ids:
        return [videos[vid] for vid in video_ids if vid in videos]

    selected: list[dict[str, Any]] = []
    for rec in videos.values():
        if rec.get("caption_status") == "ok":
            continue
        err = str(rec.get("error") or "").lower()
        if "private video" in err:
            continue
        dur = float(rec.get("duration_seconds") or 0)
        if dur < min_duration_seconds:
            continue
        title_lower = str(rec.get("title") or "").lower()
        if any(token in title_lower for token in _LIKELY_SILENT_TITLE_TOKENS):
            continue
        selected.append(rec)

    selected.sort(key=lambda r: float(r.get("duration_seconds") or 0))
    return selected


def _download_audio(yt_dlp_bin: Path, url: str, target_dir: Path, video_id: str) -> Path:
    out_tpl = str(target_dir / f"{video_id}.%(ext)s")
    proc = subprocess.run(
        [
            str(yt_dlp_bin),
            "-f",
            "bestaudio/best",
            "--no-playlist",
            "--no-warnings",
            "--retries",
            "3",
            "-o",
            out_tpl,
            url,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp audio download failed for {video_id}: {(proc.stderr or proc.stdout)[-400:]}")
    files = sorted(p for p in target_dir.iterdir() if p.is_file() and p.stem == video_id)
    if not files:
        raise FileNotFoundError(f"No audio file written by yt-dlp for {video_id}")
    return files[0]


def _decode_audio_to_float32_16k(audio_path: Path) -> Any:
    """Decode any audio container to 16 kHz mono float32 via ffmpeg (avoids PyAV 19 API drift)."""
    import numpy as np

    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-threads",
            "0",
            "-i",
            str(audio_path),
            "-f",
            "f32le",
            "-ac",
            "1",
            "-acodec",
            "pcm_f32le",
            "-ar",
            "16000",
            "-",
        ],
        capture_output=True,
        timeout=300,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")[-300:]
        raise RuntimeError(f"ffmpeg decode failed for {audio_path.name}: {err}")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def _segments_to_paragraphs(segments: list[tuple[float, str]], paragraph_seconds: float = 35.0) -> tuple[str, int]:
    if not segments:
        return "", 0
    paragraphs: list[str] = []
    bucket_start = segments[0][0]
    bucket_parts: list[str] = []
    total_words = 0

    for start_s, text in segments:
        cleaned = " ".join(text.split()).strip()
        if not cleaned:
            continue
        if bucket_parts and (start_s - bucket_start) >= paragraph_seconds:
            paragraphs.append(f"[{_format_hms(bucket_start)}] {' '.join(bucket_parts)}")
            bucket_start = start_s
            bucket_parts = [cleaned]
        else:
            bucket_parts.append(cleaned)
        total_words += len(cleaned.split())

    if bucket_parts:
        paragraphs.append(f"[{_format_hms(bucket_start)}] {' '.join(bucket_parts)}")
    return "\n\n".join(paragraphs), total_words


def run_whisper_pass(
    youtube_dir: Path,
    *,
    video_ids: list[str] | None = None,
    model_size: str = "large-v3-turbo",
    device: str = "auto",
    compute_type: str | None = None,
    yt_dlp_bin: Path | None = None,
) -> dict[str, Any]:
    """Download audio and transcribe missing spoken YouTube videos locally with faster-whisper."""
    _register_nvidia_dll_dirs()
    try:
        import ctranslate2
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed. Run `uv sync --group dev --group transcribe` in repos/mcp."
        ) from exc

    yt_dlp = find_yt_dlp(yt_dlp_bin)
    root = Path(youtube_dir)
    manifest_path = root / "manifest.json"
    transcripts_dir = root / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    targets = select_spoken_uncaptioned_videos(manifest, video_ids=video_ids)
    if not targets:
        return {"transcribed": 0, "failed": 0, "targets": []}

    resolved_device = device
    if resolved_device == "auto":
        resolved_device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
    resolved_compute = compute_type or ("float16" if resolved_device == "cuda" else "int8")

    print(
        f"Loading faster-whisper model={model_size} device={resolved_device} compute_type={resolved_compute} "
        f"for {len(targets)} video(s)...",
        flush=True,
    )
    model = WhisperModel(model_size, device=resolved_device, compute_type=resolved_compute)

    transcribed = 0
    failed = 0
    results: list[dict[str, Any]] = []

    for rec in targets:
        vid = rec["video_id"]
        title = rec.get("title") or vid
        dur_min = float(rec.get("duration_seconds") or 0) / 60.0
        print(f"-> [{vid}] ({dur_min:.1f}m) {title}", flush=True)
        try:
            with tempfile.TemporaryDirectory(prefix=f"fmc_whisper_{vid}_") as tmp:
                audio_path = _download_audio(yt_dlp, rec["url"], Path(tmp), vid)
                audio_array = _decode_audio_to_float32_16k(audio_path)
                seg_iter, info = model.transcribe(
                    audio_array,
                    language="en",
                    beam_size=1,
                    vad_filter=True,
                    initial_prompt=FREEMOCAP_WHISPER_VOCABULARY,
                )
                segments = [(float(seg.start), str(seg.text)) for seg in seg_iter]
            body, words = _segments_to_paragraphs(segments)
            if not body:
                rec["caption_status"] = "empty"
                rec["error"] = "whisper_no_speech_detected"
                failed += 1
                results.append({"video_id": vid, "status": "empty", "words": 0})
            else:
                out_file = transcripts_dir / f"{vid}.md"
                _write_transcript_markdown(
                    out_file,
                    video_id=vid,
                    title=title,
                    url=rec["url"],
                    channel=rec.get("channel") or "unknown",
                    upload_date=rec.get("upload_date"),
                    duration=rec.get("duration_seconds"),
                    playlists=rec.get("playlists") or [],
                    chapters=rec.get("chapters") or [],
                    transcript_body=body,
                )
                # Mark source_kind accurately as faster_whisper in frontmatter.
                updated_text = out_file.read_text(encoding="utf-8").replace(
                    "source_kind: youtube_captions",
                    f"source_kind: faster_whisper_{model_size}",
                    1,
                )
                out_file.write_text(updated_text, encoding="utf-8")

                rec["caption_status"] = "ok"
                rec["source_kind"] = f"faster_whisper_{model_size}"
                rec["transcript_file"] = f"transcripts/{vid}.md"
                rec["word_count"] = words
                rec["error"] = None
                rec["ingested_at"] = datetime.now(tz=UTC).isoformat()
                transcribed += 1
                print(f"   done: {words} words ({info.duration:.0f}s audio)", flush=True)
                results.append({"video_id": vid, "status": "ok", "words": words})
        except Exception as exc:
            rec["error"] = f"whisper_failed: {exc}"[:300]
            failed += 1
            print(f"   FAILED: {exc}", flush=True)
            results.append({"video_id": vid, "status": "error", "error": str(exc)[:200]})

        # Persist progress after every video so partial runs are resumable.
        manifest["updated_at"] = datetime.now(tz=UTC).isoformat()
        manifest["stats"]["transcripts_ok"] = sum(
            1 for v in manifest["videos"].values() if v.get("caption_status") == "ok"
        )
        manifest["stats"]["total_words"] = sum(int(v.get("word_count") or 0) for v in manifest["videos"].values())
        manifest["stats"]["transcripts_bytes"] = sum(p.stat().st_size for p in transcripts_dir.glob("*.md"))
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    return {
        "device": resolved_device,
        "compute_type": resolved_compute,
        "model": model_size,
        "transcribed": transcribed,
        "failed": failed,
        "results": results,
        "manifest_stats": manifest["stats"],
    }
