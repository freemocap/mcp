"""Extract structured Markdown content from freemocap.org static HTML pages."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

DEFAULT_WEBSITE_PAGES: tuple[str, ...] = (
    "index.html",
    "about-us.html",
    "services.html",
    "showcase.html",
    "resources.html",
    "download.html",
    "stats.html",
)


class _StructuredHTMLToMarkdown(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title = ""
        self._chunks: list[str] = []
        self._block_tags = {"h1", "h2", "h3", "h4", "p", "li", "section", "article", "tr"}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if lower == "title":
            self._in_title = True
        elif lower in {"h1", "h2", "h3", "h4"}:
            level = int(lower[1])
            self._chunks.append(f"\n\n{'#' * level} ")
        elif lower == "li":
            self._chunks.append("\n- ")
        elif lower == "p":
            self._chunks.append("\n\n")
        elif lower == "br":
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if lower == "title":
            self._in_title = False
        elif self._skip_depth == 0 and lower in self._block_tags:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title += data
            return
        cleaned = re.sub(r"\s+", " ", data)
        if cleaned.strip():
            self._chunks.append(cleaned)

    def markdown(self) -> str:
        raw = "".join(self._chunks)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def ingest_freemocap_website(website_repo: Path, output_dir: Path) -> dict[str, Any]:
    """Extract readable Markdown + metadata from repos/sites/freemocap_dot_org."""
    dist_dir = Path(website_repo) / "httpdocs" / "dist"
    if not dist_dir.is_dir():
        raise FileNotFoundError(f"Website dist directory not found: {dist_dir}")

    out_root = Path(output_dir)
    pages_dir = out_root / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    extracted: list[dict[str, Any]] = []
    for filename in DEFAULT_WEBSITE_PAGES:
        html_path = dist_dir / filename
        if not html_path.is_file():
            continue
        parser = _StructuredHTMLToMarkdown()
        parser.feed(html_path.read_text(encoding="utf-8", errors="replace"))
        body = parser.markdown()
        slug = html_path.stem
        md_file = pages_dir / f"{slug}.md"
        md_file.write_text(f"# {parser.title.strip() or slug}\n\n{body}\n", encoding="utf-8")
        extracted.append(
            {
                "slug": slug,
                "source_file": filename,
                "title": parser.title.strip() or slug,
                "word_count": len(body.split()),
                "markdown_file": f"pages/{slug}.md",
            }
        )

    stats_path = dist_dir / "data" / "stats_summary.json"
    stats_summary = (
        json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.is_file() else None
    )

    bib_path = dist_dir / "freemocap-publications.bib"
    bib_entries = 0
    if bib_path.is_file():
        bib_text = bib_path.read_text(encoding="utf-8", errors="replace")
        bib_entries = len(re.findall(r"^@\w+\{", bib_text, flags=re.MULTILINE))
        (out_root / "freemocap-publications.bib").write_text(bib_text, encoding="utf-8")

    manifest = {
        "schema_version": 1,
        "updated_at": datetime.now(tz=UTC).isoformat(),
        "source_dir": str(dist_dir),
        "pages": extracted,
        "publication_count": bib_entries,
        "stats_summary": stats_summary,
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "page_count": len(extracted),
        "publication_count": bib_entries,
        "output_dir": str(out_root),
    }
