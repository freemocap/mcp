"""Privacy-preserving loader for skellybot-analysis Discord CSV scrape folders."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        return list(csv.DictReader(handle))


def ingest_discord_csv_dir(scrape_dir: Path, output_dir: Path) -> dict[str, Any]:
    """Normalize a skellybot-analysis channel/forum scrape folder into thread bundles.

    Expects `messages.csv`, `threads.csv`, `users.csv`, and optional `scrape_info.json`
    produced by `skellybot_analysis.channel_scraper_main`. Preserves privacy by keeping
    only opaque author IDs (never usernames).
    """
    src = Path(scrape_dir)
    messages_csv = src / "messages.csv"
    if not messages_csv.is_file():
        raise FileNotFoundError(f"Expected messages.csv inside Discord scrape directory: {src}")

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    messages = _read_csv_rows(messages_csv)
    threads_rows = _read_csv_rows(src / "threads.csv")
    users_rows = _read_csv_rows(src / "users.csv")
    scrape_info_path = src / "scrape_info.json"
    scrape_info = (
        json.loads(scrape_info_path.read_text(encoding="utf-8"))
        if scrape_info_path.is_file()
        else {}
    )

    bot_ids = {
        row.get("user_id") or row.get("author_id") or row.get("id")
        for row in users_rows
        if str(row.get("is_bot") or row.get("bot") or "").strip().lower() in {"true", "1", "yes"}
    }
    thread_meta: dict[str, dict[str, str]] = {}
    for row in threads_rows:
        tid = row.get("thread_id") or row.get("id")
        if tid:
            thread_meta[tid] = row

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in messages:
        text = (row.get("content") or row.get("message") or row.get("text") or "").strip()
        if not text:
            continue
        author_id = row.get("author_id") or row.get("user_id") or "unknown"
        thread_id = row.get("thread_id") or row.get("channel_id") or "channel_root"
        grouped[thread_id].append(
            {
                "message_id": row.get("message_id") or row.get("id"),
                "author_id": author_id,
                "is_bot": author_id in bot_ids,
                "timestamp": row.get("timestamp") or row.get("created_at"),
                "reply_to_id": row.get("reply_to_id") or row.get("reference_message_id") or None,
                "content": text,
            }
        )

    thread_bundles: list[dict[str, Any]] = []
    for thread_id, msgs in sorted(grouped.items(), key=lambda kv: len(kv[1]), reverse=True):
        meta = thread_meta.get(thread_id, {})
        thread_bundles.append(
            {
                "thread_id": thread_id,
                "title": meta.get("thread_name") or meta.get("name") or thread_id,
                "message_count": len(msgs),
                "unique_authors": len({m["author_id"] for m in msgs}),
                "messages": msgs,
            }
        )

    output_payload = {
        "schema_version": 1,
        "updated_at": datetime.now(tz=UTC).isoformat(),
        "source_dir": str(src),
        "scrape_info": scrape_info,
        "stats": {
            "total_messages": sum(len(t["messages"]) for t in thread_bundles),
            "thread_count": len(thread_bundles),
        },
        "threads": thread_bundles,
    }
    (out_root / "threads.json").write_text(json.dumps(output_payload, indent=2) + "\n", encoding="utf-8")
    return output_payload["stats"]
