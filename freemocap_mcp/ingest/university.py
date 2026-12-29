"""Extract curriculum structure and modules from the FreeMoCap University repo."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_MODULE_CODE_RE = re.compile(r"^(\d{4})-(.+)$")


def _extract_heading_and_summary(text: str, fallback: str) -> tuple[str, str]:
    body = re.sub(r"^---\r?\n[\s\S]*?\r?\n---\r?\n?", "", text)
    h1 = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    title = h1.group(1).strip() if h1 else fallback
    summary = ""
    for block in re.split(r"\n\s*\n", body):
        stripped = block.strip()
        if not stripped or stripped.startswith(("#", "```", "|", "<", "{")):
            continue
        plain = re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", stripped))
        if len(plain) >= 20:
            summary = plain[:240]
            break
    return title, summary


def ingest_university_repo(university_repo: Path, output_dir: Path) -> dict[str, Any]:
    """Build a structured curriculum manifest from skellyuniversity/modules."""
    uni_root = Path(university_repo) / "skellyuniversity"
    modules_root = uni_root / "modules"
    if not modules_root.is_dir():
        raise FileNotFoundError(f"University modules directory not found: {modules_root}")

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    modules: list[dict[str, Any]] = []
    for md_path in sorted(modules_root.rglob("*.md")):
        rel = md_path.relative_to(modules_root).as_posix()
        stem = md_path.stem
        match = _MODULE_CODE_RE.match(stem)
        code = match.group(1) if match else None
        text = md_path.read_text(encoding="utf-8", errors="replace")
        title, summary = _extract_heading_and_summary(text, stem)
        parts = rel.split("/")
        level_folder = parts[0] if parts else ""
        track_folder = parts[1] if len(parts) > 2 else "shared"
        modules.append(
            {
                "code": code,
                "slug": stem,
                "level": level_folder,
                "track": track_folder,
                "title": title,
                "summary": summary,
                "relative_path": rel,
                "word_count": len(text.split()),
            }
        )

    curriculum_map = uni_root / "curriculum-map.md"
    if curriculum_map.is_file():
        (out_root / "curriculum-map.md").write_text(
            curriculum_map.read_text(encoding="utf-8", errors="replace"), encoding="utf-8"
        )

    manifest = {
        "schema_version": 1,
        "updated_at": datetime.now(tz=UTC).isoformat(),
        "source_dir": str(uni_root),
        "module_count": len(modules),
        "modules": modules,
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"module_count": len(modules), "output_dir": str(out_root)}
