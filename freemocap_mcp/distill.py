"""Corpus stratification, domain text normalization, and claims-ledger utilities."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_SOURCES_ROOT = Path(__file__).resolve().parents[1] / ".sources"
DEFAULT_EVIDENCE_DIR = Path(__file__).resolve().parents[1] / "soul" / "evidence"

CANONICAL_THEME_ALIASES: dict[str, str] = {
    "foundation-governance": "foundation-governance",
    "sustainability-model": "sustainability-model",
    "anti-false-scarcity-sustainability": "sustainability-model",
    "open-source-sustainability": "sustainability-model",
    "democratizing-mocap": "mission-and-open-science",
    "dual-audience-science-and-art": "mission-and-open-science",
    "dual-audience-accessibility": "mission-and-open-science",
    "universal-movement-capture": "mission-and-open-science",
    "universal-design-and-progressive-disclosure": "mission-and-open-science",
    "copyleft-and-open-science": "mission-and-open-science",
    "blender-open-source-model": "mission-and-open-science",
    "open-source-ecosystem": "mission-and-open-science",
    "open-source-vs-proprietary": "mission-and-open-science",
    "academic-incentives-critique": "mission-and-open-science",
    "ethical-democratization": "ethical-democratization",
    "privacy-and-algorithmic-equity": "ethical-democratization",
    "cs-benchmark-blindspots": "ethical-democratization",
    "education-curriculum": "education-and-onboarding",
    "educational-tool-transparency": "education-and-onboarding",
    "community-and-onboarding": "education-and-onboarding",
    "framework-accessibility-bridge": "education-and-onboarding",
    "sustainable-community-growth": "education-and-onboarding",
    "v2-architecture-vision": "v2-architecture-and-polyrepo",
    "polyrepo-and-thin-core": "v2-architecture-and-polyrepo",
    "thin-core-and-scope-discipline": "v2-architecture-and-polyrepo",
    "maintainability-and-contributor-readiness": "v2-architecture-and-polyrepo",
    "posthoc-vs-realtime-architecture": "v2-architecture-and-polyrepo",
    "cross-platform-hardware-support": "v2-architecture-and-polyrepo",
    "v0-maturity-and-rewrite-limits": "v2-architecture-and-polyrepo",
    "detector-agnostic-pipeline": "detector-and-calibration-lineage",
    "calibration-and-anipose-lineage": "detector-and-calibration-lineage",
    "v0-detector-and-calibration-stack": "detector-and-calibration-lineage",
    "biomechanical-skeleton-modeling": "detector-and-calibration-lineage",
    "scientific-validation": "detector-and-calibration-lineage",
    "commodity-hardware-resilience": "commodity-hardware-and-diagnostics",
    "camera-usb-diagnostics": "commodity-hardware-and-diagnostics",
    "calibration-diagnostics": "commodity-hardware-and-diagnostics",
    "origin-and-history": "origin-and-biography",
    "perceptuomotor-background": "origin-and-biography",
    "openpose-2017-origin": "origin-and-biography",
    "covid-origin-pivot": "origin-and-biography",
    "mocap-inaccessibility-gap": "origin-and-biography",
    "low-cost-hardware-pivot": "origin-and-biography",
    "skellycam-and-capture": "skellycam-and-capture",
    "realtime-and-posthoc-pipeline": "realtime-and-posthoc-pipeline",
    "ui-ux-and-progressive-disclosure": "ui-ux-and-progressive-disclosure",
    "ai-assisted-engineering": "ai-assisted-engineering",
    "movement-neuroscience": "movement-neuroscience",
    "validation-and-metrology": "validation-and-metrology",
    "pedagogy-and-curriculum": "pedagogy-and-curriculum",
    "practical-setup-and-workflows": "practical-setup-and-workflows",
    "historical-v0-v1-lessons": "historical-v0-v1-lessons",
}

DOMAIN_SPELLING_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    (r"\b(?:Freemo|Frimo|Primo)\s*Cap\b", "FreeMoCap"),
    (r"\b(?:Freoap|Freocap|freemocapt)\b", "FreeMoCap"),
    (r"\bSkellyy\b", "Skelly"),
    (r"\bSkelly\s+Cam\b", "SkellyCam"),
    (r"\bSkelly\s+Forge\b", "SkellyForge"),
    (r"\bSkelly\s+Tracker\b", "SkellyTracker"),
    (r"\b(?:Turuko|Taruko|Charuko|Charuco|charuko|trua)\s+board\b", "ChArUco board"),
    (r"\b(?:Turuko|Taruko|Charuko|Charuco|charuko)\b", "ChArUco"),
    (r"\bQualysis\b", "Qualisys"),
    (r"\bJonathan\s+Samir\s+Mathis\b", "Jonathan Samir Matthis"),
    (r"\bJohn\s+Mathis\b", "Jon Matthis"),
)

_COMPILED_SPELLINGS = [(re.compile(pat, flags=re.IGNORECASE), repl) for pat, repl in DOMAIN_SPELLING_REPLACEMENTS]


def normalize_domain_terms(text: str) -> str:
    """Fix recurring ASR/auto-caption misspellings of FreeMoCap domain terms."""
    out = text
    for pattern, repl in _COMPILED_SPELLINGS:
        out = pattern.sub(repl, out)
    return out


def timestamp_to_seconds(ts: str | None) -> int | None:
    """Convert `[HH:MM:SS]` or `HH:MM:SS` to integer seconds."""
    if not ts:
        return None
    m = re.search(r"(\d{1,2}):(\d{2}):(\d{2})", ts)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def build_youtube_timestamp_url(video_id: str, timestamp: str | None = None) -> str:
    """Build a direct YouTube watch URL with optional `&t=<seconds>s` anchor."""
    base = f"https://www.youtube.com/watch?v={video_id}"
    sec = timestamp_to_seconds(timestamp)
    return f"{base}&t={sec}s" if sec is not None and sec > 0 else base


def canonicalize_theme(raw_theme: str) -> str:
    """Map raw extracted theme slugs into canonical theme IDs to prevent graph soup."""
    slug = re.sub(r"[^a-z0-9-]+", "-", raw_theme.strip().lower()).strip("-")
    return CANONICAL_THEME_ALIASES.get(slug, slug)


def canonicalize_claim(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize spelling, URLs, timestamps, and canonical theme on an atomic claim."""
    vid = str(raw["video_id"]).strip()
    ts = str(raw.get("timestamp") or "[00:00:00]").strip()
    if not ts.startswith("["):
        ts = f"[{ts}]"
    return {
        "claim_id": str(raw["claim_id"]).strip(),
        "video_id": vid,
        "title": str(raw.get("title") or vid).strip(),
        "url": str(raw.get("url") or build_youtube_timestamp_url(vid, ts)),
        "upload_date": str(raw.get("upload_date") or "").strip(),
        "timestamp": ts,
        "stratum": str(raw.get("stratum") or "A").strip().upper(),
        "era": str(raw.get("era") or "v2-2025-2026").strip(),
        "epistemic_status": str(raw.get("epistemic_status") or "active").strip(),
        "category": str(raw.get("category") or "mission_value").strip(),
        "theme": canonicalize_theme(str(raw.get("theme") or "general")),
        "claim": normalize_domain_terms(str(raw.get("claim") or "").strip()),
        "quote": normalize_domain_terms(str(raw.get("quote") or "").strip()),
    }


def classify_era(upload_date: str | None, title: str, playlists: list[str]) -> str:
    """Infer bi-temporal FreeMoCap era from upload_date, title, or playlist labels."""
    year: int | None = None
    if upload_date and len(upload_date) >= 4 and upload_date[:4].isdigit():
        year = int(upload_date[:4])
    if year is None:
        m = re.search(r"\b(201\d|202\d)\b", f"{title} {' '.join(playlists)}")
        if m:
            year = int(m.group(1))

    joined = f"{title} {' '.join(playlists)}".lower()
    if year is not None:
        if year <= 2019:
            return "pre-2020-neuroscience"
        if year <= 2022:
            return "v0-2021-2022"
        if year <= 2024:
            return "v1-2023-2025"
        return "v2-2025-2026"
    if any(tok in joined for tok in ("grc2015", "neti 2016", "optic flow")):
        return "pre-2020-neuroscience"
    return "v1-2023-2025"


def classify_stratum(video: dict[str, Any]) -> str:
    """Assign a transcript to one of the five canonical distillation strata (A-E)."""
    vid = video.get("video_id", "")
    title = str(video.get("title") or "").lower()
    playlists = [str(p).lower() for p in (video.get("playlists") or [])]
    pl_blob = " | ".join(playlists)
    era = classify_era(video.get("upload_date"), str(video.get("title") or ""), video.get("playlists") or [])

    # Stratum A: Mission, Org, Strategy, State of the Skelly, NSF POSE, Flagship Podcasts/Manifesto.
    if (
        vid in {"VJrwao11HwA", "WFk2bMMKhus", "WW_WpMcbzns", "kw3hYndzzac", "Bqt8ZC5C4h8", "CNtzmHqmimU", "JkqKDZHo2Wk", "BsIHmZYT_Vg", "JKN0nhn5-s8", "iWGSv4yzzlM", "ciVeF7IQPxQ"}
        or "state of the skelly" in title
        or "nsf pose" in title
        or "nsf pose" in pl_blob
        or "podcast" in title
        or "planning and roadmapping" in title
        or "this is freemocap" in title
    ):
        return "A"

    # Stratum C: Movement Science, HMN Classes, Aaron's Validation Dissertation, Pre-2020 Neuroscience.
    if (
        vid == "qCC9H3csFxk"
        or "hmn24" in title
        or "hmn25" in title
        or "neural control" in pl_blob
        or "validation dissertation" in title
        or "humon-research-lab" in pl_blob
        or "retinal optic flow" in pl_blob
        or "neti 2016" in pl_blob
        or "grc2015" in pl_blob
        or era == "pre-2020-neuroscience"
    ):
        return "C"

    # Stratum B: Current v2 Engineering & Architecture (2025-2026 dev updates & SkellyCam 2.0).
    if (
        era == "v2-2025-2026"
        and (
            "[2025+] freemocap livestreams" in pl_blob
            or "dev update" in title
            or "skellycam" in title
            or "v2" in title
            or "ui dev planning" in title
            or "ultra skelly" in title
        )
    ):
        return "B"

    # Stratum D: Workflows, Tutorials, Q&A, Kinematic Analysis, SkellyBot AI, Capstone.
    if (
        "tutorial" in title
        or "freemocap tutorials" in pl_blob
        or "q&a" in title
        or "setting up" in title
        or "set up" in title
        or "kinematic data" in title
        or "skellybot" in pl_blob
        or "capstone" in pl_blob
        or "freemocap reviews" in pl_blob
        or "treadmill" in title
    ):
        return "D"

    # Stratum E: Historical / Archaeological v0 & v1 dev streams and work journals.
    return "E"


def stratify_youtube_corpus(youtube_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Classify all transcribed YouTube videos into Strata A-E with eras and word counts."""
    manifest_path = Path(youtube_dir) / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    videos = manifest.get("videos") or {}

    items: list[dict[str, Any]] = []
    stratum_counts: Counter[str] = Counter()
    stratum_words: Counter[str] = Counter()
    era_counts: Counter[str] = Counter()

    for vid, rec in videos.items():
        if rec.get("caption_status") != "ok":
            continue
        stratum = classify_stratum(rec)
        era = classify_era(rec.get("upload_date"), str(rec.get("title") or ""), rec.get("playlists") or [])
        words = int(rec.get("word_count") or 0)
        stratum_counts[stratum] += 1
        stratum_words[stratum] += words
        era_counts[era] += 1
        items.append(
            {
                "video_id": vid,
                "title": rec.get("title") or vid,
                "channel": rec.get("channel") or "unknown",
                "url": rec.get("url"),
                "upload_date": rec.get("upload_date"),
                "duration_seconds": rec.get("duration_seconds"),
                "word_count": words,
                "playlists": rec.get("playlists") or [],
                "source_kind": rec.get("source_kind") or "youtube_captions",
                "transcript_file": rec.get("transcript_file"),
                "stratum": stratum,
                "era": era,
            }
        )

    items.sort(key=lambda x: (x["stratum"], -(int(x["upload_date"] or 0)), x["video_id"]))

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "total_transcribed_videos": len(items),
        "total_words": sum(stratum_words.values()),
        "strata": {
            s: {"video_count": stratum_counts[s], "word_count": stratum_words[s]}
            for s in ("A", "B", "C", "D", "E")
        },
        "eras": dict(sorted(era_counts.items())),
        "videos": items,
    }
    (out_root / "stratification.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return {
        "total_transcribed_videos": payload["total_transcribed_videos"],
        "total_words": payload["total_words"],
        "strata": payload["strata"],
        "eras": payload["eras"],
    }


def load_claims_jsonl(claims_dir: Path) -> list[dict[str, Any]]:
    """Load all extracted atomic claims from *.jsonl files in `claims_dir`."""
    root = Path(claims_dir)
    if not root.is_dir():
        return []
    claims: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            claims.append(json.loads(stripped))
    return claims


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stratify and inspect FreeMoCap distillation corpus.")
    sub = parser.add_subparsers(dest="command", required=True)

    strat_p = sub.add_parser("stratify", help="Classify all transcribed videos into Strata A-E.")
    strat_p.add_argument("--youtube-dir", type=Path, default=DEFAULT_SOURCES_ROOT / "youtube")
    strat_p.add_argument("--out", type=Path, default=DEFAULT_SOURCES_ROOT / "distilled")

    args = parser.parse_args(argv)
    if args.command == "stratify":
        summary = stratify_youtube_corpus(args.youtube_dir, args.out)
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
