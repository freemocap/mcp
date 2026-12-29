"""skellylogs discovery, parsing, and bounded MCP log inspection tools."""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from freemocap_mcp.runtime import FreeMoCapRuntimeProvider

LOG_POINTER_PREFIX = "└>>"
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")

LOG_LEVEL_VALUES: dict[str, int] = {
    "ALL": 0,
    "NOTSET": 0,
    "LOOP": 3,
    "TRACE": 5,
    "DEBUG": 10,
    "INFO": 20,
    "SUCCESS": 22,
    "API": 25,
    "WARNING": 30,
    "WARN": 30,
    "ERROR": 40,
    "CRITICAL": 50,
    "FATAL": 50,
}

# Match the fixed skellylogs trailing fields from the right so pipes inside the message stay intact.
_SKELLYLOG_WITH_PID_TID_RE = re.compile(
    r"^(?P<message>.*?)\s*\|\s+"
    r"(?P<level>[A-Z]+)\s*\|\s+"
    r"(?P<delta_t>[^|]+?)\s*\|\s+"
    r"(?P<source>[^|]+?)\s*\|\s+"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}[T ][^|]+?)\s*\|\s+"
    r"PID:(?P<pid>\d+):(?P<process>[^|]+?)\s*\|\s+"
    r"TID:(?P<tid>\d+):(?P<thread>.+?)\s*$"
)

_SKELLYLOG_WO_PID_TID_RE = re.compile(
    r"^(?P<message>.*?)\s*\|\s+"
    r"(?P<level>[A-Z]+)\s*\|\s+"
    r"(?P<delta_t>[^|]+?)\s*\|\s+"
    r"(?P<source>[^|]+?)\s*\|\s+"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}[T ][^|]+?)\s*\|\s*$"
)

MAX_TAIL_ENTRIES = 500
DEFAULT_TAIL_ENTRIES = 100
DEFAULT_MAX_CHARS = 40_000


class LogEntry(BaseModel):
    """Single parsed skellylogs record (including any multiline continuation/traceback)."""

    line_number: int
    level: str
    level_value: int | None = None
    message: str
    delta_t: str | None = None
    source: str | None = None
    timestamp: str | None = None
    pid: int | None = None
    process: str | None = None
    tid: int | None = None
    thread: str | None = None


class LogFileInfo(BaseModel):
    """Metadata for a single discovered .log file."""

    filename: str
    size_bytes: int
    modified_utc: str
    is_active: bool = False


class ReadLogsResult(BaseModel):
    """Bounded, filtered view of a skellylogs file."""

    log_dir: str
    filename: str | None = None
    exists: bool
    error: str | None = None
    total_entries: int = 0
    matched_entries: int = 0
    returned_entries: int = 0
    truncated: bool = False
    level_counts: dict[str, int] = Field(default_factory=dict)
    entries: list[LogEntry] = Field(default_factory=list)


def normalize_level_name(level: str) -> tuple[str, int]:
    """Validate and resolve a standard or skellylogs custom level name."""
    cleaned = level.strip().upper()
    if cleaned not in LOG_LEVEL_VALUES:
        valid = ", ".join(["LOOP", "TRACE", "DEBUG", "INFO", "SUCCESS", "API", "WARNING", "ERROR", "CRITICAL"])
        raise ValueError(f"Unknown log level {level!r}. Valid levels: {valid}")
    canonical = "WARNING" if cleaned == "WARN" else "CRITICAL" if cleaned == "FATAL" else cleaned
    return canonical, LOG_LEVEL_VALUES[canonical]


def _parse_pointer_line(line: str, line_number: int) -> LogEntry:
    body = line[len(LOG_POINTER_PREFIX) :].lstrip()
    match = _SKELLYLOG_WITH_PID_TID_RE.match(body)
    if match is not None:
        level = match.group("level").strip().upper()
        return LogEntry(
            line_number=line_number,
            level=level,
            level_value=LOG_LEVEL_VALUES.get(level),
            message=match.group("message").strip(),
            delta_t=match.group("delta_t").strip(),
            source=match.group("source").strip(),
            timestamp=match.group("timestamp").strip(),
            pid=int(match.group("pid")),
            process=match.group("process").strip(),
            tid=int(match.group("tid")),
            thread=match.group("thread").strip(),
        )

    short_match = _SKELLYLOG_WO_PID_TID_RE.match(body)
    if short_match is not None:
        level = short_match.group("level").strip().upper()
        return LogEntry(
            line_number=line_number,
            level=level,
            level_value=LOG_LEVEL_VALUES.get(level),
            message=short_match.group("message").strip(),
            delta_t=short_match.group("delta_t").strip(),
            source=short_match.group("source").strip(),
            timestamp=short_match.group("timestamp").strip(),
        )

    return LogEntry(
        line_number=line_number,
        level="UNKNOWN",
        level_value=None,
        message=body,
    )


def parse_skellylogs_text(text: str) -> list[LogEntry]:
    """Parse skellylogs file text, keeping multiline tracebacks attached to their record."""
    entries: list[LogEntry] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        clean_line = ANSI_ESCAPE_RE.sub("", raw_line)
        if clean_line.startswith(LOG_POINTER_PREFIX):
            entries.append(_parse_pointer_line(clean_line, line_number))
        elif entries:
            entries[-1].message = f"{entries[-1].message}\n{clean_line}" if entries[-1].message else clean_line
        elif clean_line.strip():
            entries.append(
                LogEntry(
                    line_number=line_number,
                    level="UNKNOWN",
                    level_value=None,
                    message=clean_line,
                )
            )
    return entries


def list_log_files(provider: FreeMoCapRuntimeProvider, *, limit: int = 20) -> list[LogFileInfo]:
    """List .log files inside the provider's log directory, newest first."""
    log_dir = provider.get_log_dir()
    if not log_dir.exists() or not log_dir.is_dir():
        return []

    bounded_limit = max(1, min(limit, 200))
    active = provider.get_active_log_file()
    active_resolved = active.resolve() if active is not None and active.exists() else None

    candidates = [p for p in log_dir.iterdir() if p.is_file() and p.suffix.lower() == ".log"]
    candidates.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)

    results: list[LogFileInfo] = []
    for path in candidates[:bounded_limit]:
        stat = path.stat()
        results.append(
            LogFileInfo(
                filename=path.name,
                size_bytes=stat.st_size,
                modified_utc=datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
                is_active=active_resolved is not None and path.resolve() == active_resolved,
            )
        )
    return results


def _resolve_log_file(provider: FreeMoCapRuntimeProvider, filename: str | None) -> tuple[Path | None, str | None]:
    log_dir = provider.get_log_dir()
    if filename is not None:
        if Path(filename).is_absolute() or "/" in filename or "\\" in filename or ".." in filename:
            return None, "Invalid filename: specify a bare .log filename from list_logs()."
        if not log_dir.exists():
            return None, f"Log directory does not exist: {log_dir}"
        candidate = (log_dir / filename).resolve()
        log_dir_resolved = log_dir.resolve()
        if candidate.parent != log_dir_resolved:
            return None, "Invalid filename: path escapes the configured log directory."
        if not candidate.exists() or not candidate.is_file():
            return None, f"Log file not found: {filename}"
        return candidate, None

    active = provider.get_active_log_file()
    if active is not None and active.exists() and active.is_file():
        return active, None

    files = list_log_files(provider, limit=1)
    if not files:
        return None, f"No .log files found in {log_dir}"
    return log_dir / files[0].filename, None


def read_log_entries(
    provider: FreeMoCapRuntimeProvider,
    *,
    filename: str | None = None,
    min_level: str | None = None,
    level: str | None = None,
    logger_contains: str | None = None,
    query: str | None = None,
    tail: int = DEFAULT_TAIL_ENTRIES,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> ReadLogsResult:
    """Read and filter a skellylogs file with strict entry and character bounds."""
    log_dir = provider.get_log_dir()
    target, error = _resolve_log_file(provider, filename)
    if error is not None or target is None:
        return ReadLogsResult(log_dir=str(log_dir), filename=filename, exists=False, error=error)

    try:
        min_level_value = normalize_level_name(min_level)[1] if min_level is not None else None
        exact_level_name = normalize_level_name(level)[0] if level is not None else None
    except ValueError as exc:
        return ReadLogsResult(log_dir=str(log_dir), filename=target.name, exists=True, error=str(exc))

    text = target.read_text(encoding="utf-8", errors="replace")
    all_entries = parse_skellylogs_text(text)
    level_counts = dict(Counter(entry.level for entry in all_entries))

    source_filter = logger_contains.lower() if logger_contains else None
    query_filter = query.lower() if query else None

    filtered: list[LogEntry] = []
    for entry in all_entries:
        if exact_level_name is not None and entry.level != exact_level_name:
            continue
        if min_level_value is not None and (entry.level_value is None or entry.level_value < min_level_value):
            continue
        if source_filter is not None and (not entry.source or source_filter not in entry.source.lower()):
            continue
        if query_filter is not None:
            haystack = f"{entry.message}\n{entry.source or ''}".lower()
            if query_filter not in haystack:
                continue
        filtered.append(entry)

    bounded_tail = max(1, min(tail, MAX_TAIL_ENTRIES))
    truncated = len(filtered) > bounded_tail
    selected = filtered[-bounded_tail:]

    # Enforce character budget keeping the most recent matching entries.
    budget = max(1_000, min(max_chars, 200_000))
    kept_reversed: list[LogEntry] = []
    used_chars = 0
    for entry in reversed(selected):
        entry_len = len(entry.message) + len(entry.source or "") + 64
        if kept_reversed and used_chars + entry_len > budget:
            truncated = True
            break
        kept_reversed.append(entry)
        used_chars += entry_len
    kept = list(reversed(kept_reversed))

    return ReadLogsResult(
        log_dir=str(log_dir),
        filename=target.name,
        exists=True,
        total_entries=len(all_entries),
        matched_entries=len(filtered),
        returned_entries=len(kept),
        truncated=truncated,
        level_counts=level_counts,
        entries=kept,
    )


def format_latest_log_summary(provider: FreeMoCapRuntimeProvider) -> str:
    """Render a compact diagnostic summary for the freemocap://logs/latest resource."""
    warnings_and_errors = read_log_entries(provider, min_level="WARNING", tail=40)
    if not warnings_and_errors.exists:
        return f"No FreeMoCap logs available in `{warnings_and_errors.log_dir}` ({warnings_and_errors.error})."

    lines = [
        f"# Latest FreeMoCap Log: {warnings_and_errors.filename}",
        f"- Log directory: `{warnings_and_errors.log_dir}`",
        f"- Total entries: {warnings_and_errors.total_entries}",
        f"- Level counts: {warnings_and_errors.level_counts}",
        "",
    ]

    if warnings_and_errors.entries:
        lines.append("## Recent WARNING / ERROR / CRITICAL Entries")
        for entry in warnings_and_errors.entries:
            ts = entry.timestamp or "no-ts"
            src = entry.source or "unknown-source"
            lines.append(f"- [{entry.level}] ({ts}) `{src}`: {entry.message}")
    else:
        recent = read_log_entries(provider, tail=20)
        lines.append("## No Warnings or Errors — Most Recent Entries")
        for entry in recent.entries:
            ts = entry.timestamp or "no-ts"
            src = entry.source or "unknown-source"
            lines.append(f"- [{entry.level}] ({ts}) `{src}`: {entry.message}")

    return "\n".join(lines)


def register_log_tools(mcp: FastMCP, provider: FreeMoCapRuntimeProvider) -> None:
    """Register read-only skellylogs tools and the latest-log resource."""

    @mcp.tool()
    def list_logs(limit: int = 20) -> dict[str, Any]:
        """List recent FreeMoCap skellylogs files (newest first)."""
        files = list_log_files(provider, limit=limit)
        return {
            "log_dir": str(provider.get_log_dir()),
            "count": len(files),
            "files": [item.model_dump() for item in files],
        }

    @mcp.tool()
    def read_logs(
        filename: str | None = None,
        min_level: str | None = None,
        level: str | None = None,
        logger_contains: str | None = None,
        query: str | None = None,
        tail: int = DEFAULT_TAIL_ENTRIES,
    ) -> dict[str, Any]:
        """Read and filter a FreeMoCap skellylogs file.

        Supports standard Python levels plus skellylogs custom levels:
        LOOP (3), TRACE (5), SUCCESS (22), and API (25). Defaults to the
        active or most recent log file.
        """
        result = read_log_entries(
            provider,
            filename=filename,
            min_level=min_level,
            level=level,
            logger_contains=logger_contains,
            query=query,
            tail=tail,
        )
        return result.model_dump()

    @mcp.resource("freemocap://logs/latest")
    def latest_log_resource() -> str:
        """Compact summary and recent warnings/errors from the latest FreeMoCap log."""
        return format_latest_log_summary(provider)
