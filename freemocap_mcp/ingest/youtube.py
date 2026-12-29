"""Incremental YouTube catalog + caption transcript ingester using yt-dlp."""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_YOUTUBE_CHANNELS: tuple[tuple[str, str], ...] = (
    ("jonmatthis", "https://www.youtube.com/@jonmatthis"),
    ("skelly-freemocap", "https://www.youtube.com/@skelly-freemocap"),
)

DEFAULT_EXTRA_VIDEO_URLS: tuple[tuple[str, str], ...] = (
    ("WW_WpMcbzns", "https://www.youtube.com/watch?v=WW_WpMcbzns"),
    ("kw3hYndzzac", "https://www.youtube.com/watch?v=kw3hYndzzac"),
    ("Bqt8ZC5C4h8", "https://www.youtube.com/watch?v=Bqt8ZC5C4h8"),
)

_VTT_TIME_RE = re.compile(
    r"^(?P<start>(?:\d{2}:)?\d{2}:\d{2}\.\d{3})\s+-->\s+(?P<end>(?:\d{2}:)?\d{2}:\d{2}\.\d{3})"
)
_INLINE_TAG_RE = re.compile(r"<[^>]+>")


def find_yt_dlp(explicit: Path | None = None) -> Path:
    """Locate a working yt-dlp executable (explicit path, PATH, or sibling video_eater venv)."""
    if explicit is not None:
        if explicit.is_file():
            return explicit
        raise FileNotFoundError(f"yt-dlp executable not found at {explicit}")

    from_path = shutil.which("yt-dlp")
    if from_path:
        return Path(from_path)

    candidates = [
        Path.home() / "code-stuff" / "github" / "jonmatthis" / "video_eater" / ".venv" / "Scripts" / "yt-dlp.exe",
        Path.home() / "code-stuff" / "github" / "jonmatthis" / "video_eater" / ".venv" / "bin" / "yt-dlp",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate yt-dlp. Install yt-dlp or pass --yt-dlp <path>.")


def _timestamp_to_seconds(ts: str) -> float:
    parts = ts.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return int(parts[0]) * 60 + float(parts[1])


def _format_hms(seconds: float) -> str:
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def parse_vtt_to_timestamped_markdown(
    vtt_text: str,
    *,
    paragraph_seconds: float = 35.0,
) -> tuple[str, int]:
    """Deduplicate rolling WebVTT cues into readable timestamped Markdown paragraphs."""
    cues: list[tuple[float, str]] = []
    lines = vtt_text.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        match = _VTT_TIME_RE.match(line)
        if not match:
            i += 1
            continue
        start_s = _timestamp_to_seconds(match.group("start"))
        i += 1
        cue_lines: list[str] = []
        while i < len(lines) and lines[i].strip():
            cleaned = html.unescape(_INLINE_TAG_RE.sub("", lines[i])).strip()
            if cleaned:
                cue_lines.append(cleaned)
            i += 1
        if cue_lines:
            cues.append((start_s, " ".join(cue_lines)))

    # YouTube auto-captions emit rolling 2-line windows where cue N+1 repeats the tail of cue N.
    deduped: list[tuple[float, str]] = []
    seen_recent: list[str] = []
    for start_s, text in cues:
        norm = re.sub(r"\s+", " ", text).strip()
        if not norm:
            continue
        if seen_recent and norm == seen_recent[-1]:
            continue
        # Strip exact prefix overlap with previous cue.
        if deduped:
            prev = deduped[-1][1]
            if norm.startswith(prev):
                delta = norm[len(prev) :].strip()
                if not delta:
                    continue
                norm = delta
            elif prev.endswith(norm):
                continue
            else:
                prev_words = prev.split()
                cur_words = norm.split()
                max_ov = min(len(prev_words), len(cur_words), 18)
                overlap = 0
                for k in range(max_ov, 1, -1):
                    if prev_words[-k:] == cur_words[:k]:
                        overlap = k
                        break
                if overlap:
                    norm = " ".join(cur_words[overlap:]).strip()
                    if not norm:
                        continue
        deduped.append((start_s, norm))
        seen_recent.append(norm)
        if len(seen_recent) > 5:
            seen_recent.pop(0)

    if not deduped:
        return "", 0

    paragraphs: list[str] = []
    bucket_start = deduped[0][0]
    bucket_parts: list[str] = []
    total_words = 0

    for start_s, segment in deduped:
        if bucket_parts and (start_s - bucket_start) >= paragraph_seconds:
            paragraphs.append(f"[{_format_hms(bucket_start)}] {' '.join(bucket_parts)}")
            bucket_start = start_s
            bucket_parts = [segment]
        else:
            bucket_parts.append(segment)
        total_words += len(segment.split())

    if bucket_parts:
        paragraphs.append(f"[{_format_hms(bucket_start)}] {' '.join(bucket_parts)}")

    return "\n\n".join(paragraphs), total_words


def _run_flat_catalog(yt_dlp_bin: Path, url: str) -> list[dict[str, Any]]:
    proc = subprocess.run(
        [str(yt_dlp_bin), "--flat-playlist", "--dump-single-json", "--no-warnings", url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if proc.returncode != 0 or not proc.stdout.strip().startswith("{"):
        return []
    data = json.loads(proc.stdout)
    entries = data.get("entries")
    return entries if isinstance(entries, list) else []


def _fetch_single_video_transcript(
    yt_dlp_bin: Path,
    video_id: str,
    url: str,
) -> tuple[str, str, str | None, dict[str, Any]]:
    """Fetch English VTT captions + basic metadata without downloading video bytes."""
    with tempfile.TemporaryDirectory(prefix=f"yt_sub_{video_id}_") as tmp:
        tmp_dir = Path(tmp)
        proc = subprocess.run(
            [
                str(yt_dlp_bin),
                "--skip-download",
                "--write-subs",
                "--write-auto-subs",
                "--write-info-json",
                "--sub-langs",
                "en,en-orig,en-US,en-GB",
                "--sub-format",
                "vtt",
                "--no-warnings",
                "--retries",
                "2",
                "-o",
                str(tmp_dir / "%(id)s.%(ext)s"),
                url,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )

        info_meta: dict[str, Any] = {}
        info_file = tmp_dir / f"{video_id}.info.json"
        if info_file.is_file():
            try:
                raw_info = json.loads(info_file.read_text(encoding="utf-8", errors="replace"))
                info_meta = {
                    "title": raw_info.get("title"),
                    "upload_date": raw_info.get("upload_date"),
                    "duration": raw_info.get("duration"),
                    "description": (raw_info.get("description") or "")[:4000],
                    "chapters": raw_info.get("chapters") or [],
                    "channel": raw_info.get("channel") or raw_info.get("uploader"),
                    "was_live": bool(raw_info.get("was_live")),
                }
            except json.JSONDecodeError:
                info_meta = {}

        vtt_files = sorted(tmp_dir.glob("*.vtt"))
        if not vtt_files:
            err_tail = (proc.stderr or "").strip().splitlines()[-1:] or ["no_english_captions"]
            return "missing", "", err_tail[0][:240], info_meta

        # Prefer exact .en.vtt or .en-orig.vtt over regional fallbacks.
        preferred = next((p for p in vtt_files if p.name.endswith(".en.vtt")), None)
        if preferred is None:
            preferred = next((p for p in vtt_files if ".en-orig." in p.name), vtt_files[0])

        vtt_text = preferred.read_text(encoding="utf-8", errors="replace")
        return "ok", vtt_text, None, info_meta


def _write_transcript_markdown(
    out_file: Path,
    *,
    video_id: str,
    title: str,
    url: str,
    channel: str,
    upload_date: str | None,
    duration: float | None,
    playlists: list[str],
    chapters: list[dict[str, Any]],
    transcript_body: str,
) -> None:
    header_lines = [
        "---",
        f"video_id: {json.dumps(video_id)}",
        f"title: {json.dumps(title)}",
        f"url: {json.dumps(url)}",
        f"channel: {json.dumps(channel)}",
        f"upload_date: {json.dumps(upload_date)}",
        f"duration_seconds: {int(duration) if isinstance(duration, (int, float)) else 'null'}",
        f"playlists: {json.dumps(playlists)}",
        "source_kind: youtube_captions",
        "---",
        "",
        f"# {title}",
        "",
    ]
    if chapters:
        header_lines.append("## Chapters")
        for ch in chapters:
            start = _format_hms(float(ch.get("start_time") or 0))
            header_lines.append(f"- `[{start}]` {ch.get('title', '')}")
        header_lines.append("")
    header_lines.append("## Transcript")
    header_lines.append("")
    header_lines.append(transcript_body)
    header_lines.append("")
    out_file.write_text("\n".join(header_lines), encoding="utf-8")


def ingest_youtube_sources(
    output_dir: Path,
    *,
    yt_dlp_bin: Path | None = None,
    channels: tuple[tuple[str, str], ...] = DEFAULT_YOUTUBE_CHANNELS,
    extra_videos: tuple[tuple[str, str], ...] = DEFAULT_EXTRA_VIDEO_URLS,
    skip_existing: bool = True,
    max_workers: int = 4,
    limit: int | None = None,
) -> dict[str, Any]:
    """Catalog channels/playlists and incrementally pull clean timestamped VTT transcripts."""
    yt_dlp = find_yt_dlp(yt_dlp_bin)
    out_root = Path(output_dir)
    transcripts_dir = out_root / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_root / "manifest.json"

    existing_manifest: dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing_manifest = {}
    existing_videos: dict[str, dict[str, Any]] = dict(existing_manifest.get("videos") or {})

    catalog: dict[str, dict[str, Any]] = {}
    playlists_index: list[dict[str, Any]] = []

    def upsert_video(
        video_id: str,
        *,
        title: str | None,
        url: str,
        channel: str,
        duration: float | None = None,
        source_tab: str | None = None,
        playlist_title: str | None = None,
    ) -> None:
        if not video_id:
            return
        rec = catalog.setdefault(
            video_id,
            {
                "video_id": video_id,
                "title": title or existing_videos.get(video_id, {}).get("title") or video_id,
                "url": url,
                "channel": channel,
                "duration_seconds": duration,
                "tabs": [],
                "playlists": [],
            },
        )
        if title and (rec["title"] == video_id or not rec["title"]):
            rec["title"] = title
        if duration is not None and rec["duration_seconds"] is None:
            rec["duration_seconds"] = duration
        if source_tab and source_tab not in rec["tabs"]:
            rec["tabs"].append(source_tab)
        if playlist_title and playlist_title not in rec["playlists"]:
            rec["playlists"].append(playlist_title)

    for channel_slug, base_url in channels:
        for tab in ("videos", "streams"):
            entries = _run_flat_catalog(yt_dlp, f"{base_url}/{tab}")
            for entry in entries:
                vid = entry.get("id")
                if not isinstance(vid, str):
                    continue
                upsert_video(
                    vid,
                    title=entry.get("title"),
                    url=f"https://www.youtube.com/watch?v={vid}",
                    channel=channel_slug,
                    duration=entry.get("duration"),
                    source_tab=tab,
                )

        playlist_entries = _run_flat_catalog(yt_dlp, f"{base_url}/playlists")
        for pl in playlist_entries:
            pl_id = pl.get("id")
            pl_title = pl.get("title") or pl_id
            if not isinstance(pl_id, str):
                continue
            pl_url = f"https://www.youtube.com/playlist?list={pl_id}"
            pl_items = _run_flat_catalog(yt_dlp, pl_url)
            playlists_index.append(
                {
                    "playlist_id": pl_id,
                    "title": pl_title,
                    "channel": channel_slug,
                    "url": pl_url,
                    "video_count": len(pl_items),
                }
            )
            for item in pl_items:
                vid = item.get("id")
                if not isinstance(vid, str):
                    continue
                upsert_video(
                    vid,
                    title=item.get("title"),
                    url=f"https://www.youtube.com/watch?v={vid}",
                    channel=channel_slug,
                    duration=item.get("duration"),
                    playlist_title=str(pl_title),
                )

    for vid, url in extra_videos:
        upsert_video(vid, title=None, url=url, channel="external", source_tab="extra")

    # Determine which videos need caption download.
    to_fetch: list[dict[str, Any]] = []
    for vid, rec in catalog.items():
        prev = existing_videos.get(vid)
        transcript_file = transcripts_dir / f"{vid}.md"
        if skip_existing and prev and prev.get("caption_status") == "ok" and transcript_file.is_file():
            merged = {**prev, **rec}
            merged["caption_status"] = "ok"
            merged["transcript_file"] = f"transcripts/{vid}.md"
            existing_videos[vid] = merged
        else:
            to_fetch.append(rec)

    if limit is not None:
        to_fetch = to_fetch[: max(0, limit)]

    fetched_ok = 0
    fetched_missing = 0

    def worker(rec: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        vid = rec["video_id"]
        status, vtt_text, err_msg, meta = _fetch_single_video_transcript(yt_dlp, vid, rec["url"])
        updated = dict(rec)
        if meta.get("title"):
            updated["title"] = meta["title"]
        if meta.get("upload_date"):
            updated["upload_date"] = meta["upload_date"]
        if meta.get("duration") is not None:
            updated["duration_seconds"] = meta["duration"]
        if meta.get("description"):
            updated["description"] = meta["description"]
        if meta.get("chapters"):
            updated["chapters"] = meta["chapters"]
        updated["was_live"] = bool(meta.get("was_live"))
        updated["ingested_at"] = datetime.now(tz=UTC).isoformat()

        if status == "ok":
            body, words = parse_vtt_to_timestamped_markdown(vtt_text)
            if body:
                transcript_file = transcripts_dir / f"{vid}.md"
                _write_transcript_markdown(
                    transcript_file,
                    video_id=vid,
                    title=updated["title"],
                    url=updated["url"],
                    channel=updated["channel"],
                    upload_date=updated.get("upload_date"),
                    duration=updated.get("duration_seconds"),
                    playlists=updated.get("playlists", []),
                    chapters=updated.get("chapters", []),
                    transcript_body=body,
                )
                updated["caption_status"] = "ok"
                updated["transcript_file"] = f"transcripts/{vid}.md"
                updated["word_count"] = words
                updated["error"] = None
            else:
                updated["caption_status"] = "empty"
                updated["error"] = "vtt_had_no_text"
        else:
            updated["caption_status"] = "missing"
            updated["error"] = err_msg
        return vid, updated

    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, 8))) as pool:
        futures = [pool.submit(worker, rec) for rec in to_fetch]
        for fut in as_completed(futures):
            vid, updated = fut.result()
            existing_videos[vid] = updated
            if updated.get("caption_status") == "ok":
                fetched_ok += 1
            else:
                fetched_missing += 1

    total_bytes = sum(p.stat().st_size for p in transcripts_dir.glob("*.md"))
    total_words = sum(int(v.get("word_count") or 0) for v in existing_videos.values())
    ok_total = sum(1 for v in existing_videos.values() if v.get("caption_status") == "ok")

    manifest = {
        "schema_version": 1,
        "updated_at": datetime.now(tz=UTC).isoformat(),
        "stats": {
            "catalog_videos": len(catalog),
            "tracked_videos": len(existing_videos),
            "transcripts_ok": ok_total,
            "fetched_ok_this_run": fetched_ok,
            "fetched_missing_this_run": fetched_missing,
            "total_words": total_words,
            "transcripts_bytes": total_bytes,
            "playlist_count": len(playlists_index),
        },
        "playlists": playlists_index,
        "videos": existing_videos,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest["stats"]
