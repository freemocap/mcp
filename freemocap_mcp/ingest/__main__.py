"""CLI entrypoint for incremental source ingestion (`python -m freemocap_mcp.ingest`)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from freemocap_mcp.ingest.discord_csv import ingest_discord_csv_dir
from freemocap_mcp.ingest.university import ingest_university_repo
from freemocap_mcp.ingest.website import ingest_freemocap_website
from freemocap_mcp.ingest.whisper_pass import run_whisper_pass
from freemocap_mcp.ingest.youtube import ingest_youtube_sources

DEFAULT_SOURCES_ROOT = Path(__file__).resolve().parents[2] / ".sources"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest FreeMoCap institutional knowledge sources.")
    sub = parser.add_subparsers(dest="command", required=True)

    yt_p = sub.add_parser("youtube", help="Incrementally pull YouTube channel/playlist captions via yt-dlp.")
    yt_p.add_argument("--out", type=Path, default=DEFAULT_SOURCES_ROOT / "youtube")
    yt_p.add_argument("--yt-dlp", type=Path, default=None)
    yt_p.add_argument("--workers", type=int, default=4)
    yt_p.add_argument("--limit", type=int, default=None)
    yt_p.add_argument("--force", action="store_true", help="Re-download existing transcripts.")

    web_p = sub.add_parser("website", help="Extract structured Markdown from freemocap_dot_org.")
    web_p.add_argument("--repo", type=Path, required=True)
    web_p.add_argument("--out", type=Path, default=DEFAULT_SOURCES_ROOT / "website")

    uni_p = sub.add_parser("university", help="Extract curriculum manifest from FreeMoCap University repo.")
    uni_p.add_argument("--repo", type=Path, required=True)
    uni_p.add_argument("--out", type=Path, default=DEFAULT_SOURCES_ROOT / "university")

    disc_p = sub.add_parser("discord", help="Normalize a skellybot-analysis Discord CSV scrape folder.")
    disc_p.add_argument("--scrape-dir", type=Path, required=True)
    disc_p.add_argument("--out", type=Path, default=DEFAULT_SOURCES_ROOT / "discord")

    wh_p = sub.add_parser("whisper", help="Run local faster-whisper transcription on uncaptioned spoken YouTube videos.")
    wh_p.add_argument("--youtube-dir", type=Path, default=DEFAULT_SOURCES_ROOT / "youtube")
    wh_p.add_argument("--video-id", action="append", dest="video_ids", default=None)
    wh_p.add_argument("--model", default="large-v3-turbo")
    wh_p.add_argument("--device", default="auto")
    wh_p.add_argument("--yt-dlp", type=Path, default=None)

    args = parser.parse_args(argv)

    if args.command == "youtube":
        stats = ingest_youtube_sources(
            args.out,
            yt_dlp_bin=args.yt_dlp,
            skip_existing=not args.force,
            max_workers=args.workers,
            limit=args.limit,
        )
    elif args.command == "website":
        stats = ingest_freemocap_website(args.repo, args.out)
    elif args.command == "university":
        stats = ingest_university_repo(args.repo, args.out)
    elif args.command == "whisper":
        stats = run_whisper_pass(
            args.youtube_dir,
            video_ids=args.video_ids,
            model_size=args.model,
            device=args.device,
            yt_dlp_bin=args.yt_dlp,
        )
    else:
        stats = ingest_discord_csv_dir(args.scrape_dir, args.out)

    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
