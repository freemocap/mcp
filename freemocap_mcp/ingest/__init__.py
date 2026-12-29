"""Repeatable, incremental source ingestion pipelines for the FreeMoCap Soul knowledge graph."""

from freemocap_mcp.ingest.discord_csv import ingest_discord_csv_dir
from freemocap_mcp.ingest.university import ingest_university_repo
from freemocap_mcp.ingest.website import ingest_freemocap_website
from freemocap_mcp.ingest.youtube import (
    DEFAULT_EXTRA_VIDEO_URLS,
    DEFAULT_YOUTUBE_CHANNELS,
    ingest_youtube_sources,
    parse_vtt_to_timestamped_markdown,
)

__all__ = [
    "DEFAULT_EXTRA_VIDEO_URLS",
    "DEFAULT_YOUTUBE_CHANNELS",
    "ingest_discord_csv_dir",
    "ingest_freemocap_website",
    "ingest_university_repo",
    "ingest_youtube_sources",
    "parse_vtt_to_timestamped_markdown",
]
