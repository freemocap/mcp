"""Export the compiled FreeMoCap SQLite knowledge graph into a ready-to-explore Obsidian vault."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from freemocap_mcp.knowledge import resolve_default_knowledge_db

DEFAULT_OBSIDIAN_VAULT_DIR = Path(__file__).resolve().parents[1] / ".obsidian-vault"


class ObsidianExportStats(BaseModel):
    """Summary returned after exporting knowledge.db into an Obsidian vault."""

    vault_dir: str
    node_notes: int
    evidence_theme_notes: int
    evidence_video_notes: int
    total_notes: int
    edge_links: int


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _safe_slug(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw.strip()).strip("-")
    return cleaned or "untitled"


def _vault_rel_path_for_node(node: dict[str, Any]) -> str:
    """Return deterministic, collision-free vault-relative path (without .md) for a DB node."""
    nid = str(node["id"])
    node_type = str(node["node_type"])
    section = str(node["section"])
    if node_type == "repo":
        repo_slug = _safe_slug(nid.removeprefix("repo/"))
        return f"repos/repo-{repo_slug}"
    if section == "soul":
        parts = [p for p in nid.split("/") if p]
        slug = _safe_slug(parts[-1]) if parts else _safe_slug(nid)
        return f"soul/{_safe_slug(node_type)}/{slug}"
    safe_parts = [_safe_slug(p) for p in nid.split("/") if p]
    return "docs/" + "/".join(safe_parts)


def _wikilink(rel_no_ext: str, label: str | None = None) -> str:
    if label:
        safe_label = label.replace("|", "-").replace("[", "(").replace("]", ")")
        return f"[[{rel_no_ext}|{safe_label}]]"
    return f"[[{rel_no_ext}]]"


def _hex_to_rgb_int(hex_color: str) -> int:
    return int(hex_color.lstrip("#"), 16)


def _build_obsidian_graph_config() -> dict[str, Any]:
    """Pre-configure Obsidian's force-directed Graph View in FreeMoCap's Skull palette."""
    color_groups = [
        {"query": "tag:#type/repo", "color": {"a": 1, "rgb": _hex_to_rgb_int("#4cafb4")}},
        {"query": "tag:#type/invariant", "color": {"a": 1, "rgb": _hex_to_rgb_int("#f0b071")}},
        {"query": "tag:#type/philosophy", "color": {"a": 1, "rgb": _hex_to_rgb_int("#b695f8")}},
        {"query": "tag:#type/concept", "color": {"a": 1, "rgb": _hex_to_rgb_int("#70d269")}},
        {"query": "tag:#type/diagnostic", "color": {"a": 1, "rgb": _hex_to_rgb_int("#f56e6f")}},
        {"query": "tag:#type/evidence-theme", "color": {"a": 1, "rgb": _hex_to_rgb_int("#68b7bb")}},
        {"query": "tag:#type/source OR tag:#type/evidence-video", "color": {"a": 1, "rgb": _hex_to_rgb_int("#86c2c5")}},
        {
            "query": "tag:#status/historical OR tag:#status/superseded",
            "color": {"a": 1, "rgb": _hex_to_rgb_int("#7a8485")},
        },
        {"query": "tag:#stub", "color": {"a": 1, "rgb": _hex_to_rgb_int("#485253")}},
    ]
    return {
        "collapse-filter": False,
        "search": "-tag:#stub",
        "showTags": False,
        "showAttachments": False,
        "hideUnresolved": False,
        "showOrphans": True,
        "collapse-color-groups": False,
        "colorGroups": color_groups,
        "collapse-display": False,
        "showArrow": True,
        "textFadeMultiplier": -0.5,
        "nodeSizeMultiplier": 1.15,
        "lineSizeMultiplier": 0.9,
        "collapse-forces": False,
        "centerStrength": 0.45,
        "repelStrength": 12,
        "linkStrength": 0.85,
        "linkDistance": 210,
        "scale": 0.9,
        "close": False,
    }


def export_obsidian_vault(
    db_path: Path | None = None,
    out_dir: Path = DEFAULT_OBSIDIAN_VAULT_DIR,
    *,
    include_stubs: bool = True,
    include_evidence: bool = True,
) -> ObsidianExportStats:
    """Export all nodes, directed edges, and timestamped evidence claims into an Obsidian vault."""
    resolved_db = Path(db_path) if db_path is not None else resolve_default_knowledge_db()
    if resolved_db is None or not resolved_db.is_file():
        raise FileNotFoundError(
            "Knowledge index database not found. Build it first with `python -m freemocap_mcp.knowledge`."
        )

    conn = sqlite3.connect(f"file:{resolved_db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        node_rows = [dict(r) for r in conn.execute("SELECT * FROM nodes ORDER BY id").fetchall()]
        edge_rows = [dict(r) for r in conn.execute("SELECT * FROM edges ORDER BY source_id, relation, target_id").fetchall()]
        has_evidence = (
            conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'evidence'").fetchone()
            is not None
        )
        evidence_rows = (
            [dict(r) for r in conn.execute("SELECT * FROM evidence ORDER BY stratum, upload_date DESC, timestamp").fetchall()]
            if (include_evidence and has_evidence)
            else []
        )
    finally:
        conn.close()

    if not include_stubs:
        node_rows = [n for n in node_rows if not n["is_stub"]]

    vault = Path(out_dir)
    if vault.exists():
        for sub in ("repos", "soul", "docs", "evidence"):
            target = vault / sub
            if target.exists():
                shutil.rmtree(target)
    vault.mkdir(parents=True, exist_ok=True)

    node_by_id: dict[str, dict[str, Any]] = {n["id"]: n for n in node_rows}
    path_by_id: dict[str, str] = {n["id"]: _vault_rel_path_for_node(n) for n in node_rows}

    outgoing_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    incoming_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    edge_count = 0
    for edge in edge_rows:
        src, tgt = edge["source_id"], edge["target_id"]
        if src in path_by_id and tgt in path_by_id:
            outgoing_by_id[src].append(edge)
            incoming_by_id[tgt].append(edge)
            edge_count += 1

    # Map YouTube video IDs mentioned in Soul node sources -> Soul node IDs so Evidence video cards link into Soul!
    video_to_soul_ids: dict[str, list[str]] = defaultdict(list)
    for node in node_rows:
        if node["section"] != "soul":
            continue
        meta = json.loads(node["metadata_json"] or "{}")
        for src in meta.get("sources") or []:
            url = str(src.get("url") or "")
            m = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", url)
            if m and node["id"] not in video_to_soul_ids[m.group(1)]:
                video_to_soul_ids[m.group(1)].append(node["id"])

    # 1. Write all graph nodes (Repos, Soul, Federated Docs).
    for node in node_rows:
        nid = node["id"]
        rel_no_ext = path_by_id[nid]
        file_path = vault / f"{rel_no_ext}.md"
        file_path.parent.mkdir(parents=True, exist_ok=True)

        meta = json.loads(node["metadata_json"] or "{}")
        audiences = json.loads(node["audience_json"] or "[]")
        node_type = str(node["node_type"])
        status = str(meta.get("status") or "active")
        era = str(meta.get("era") or "")

        tags: list[str] = [f"type/{node_type}", f"section/{node['section']}"]
        if node["repo_id"]:
            tags.append(f"repo/{node['repo_id']}")
        if node["is_stub"]:
            tags.append("stub")
        if status:
            tags.append(f"status/{status}")
        if era:
            tags.append(f"era/{era}")
        for extra_tag in meta.get("tags") or []:
            clean_tag = str(extra_tag).lstrip("#")
            if clean_tag not in tags:
                tags.append(clean_tag)

        fm_lines = [
            "---",
            f"id: {_yaml_quote(nid)}",
            f"title: {_yaml_quote(str(node['title']))}",
            f"type: {_yaml_quote(node_type)}",
            f"section: {_yaml_quote(str(node['section']))}",
            f"repo: {_yaml_quote(str(node['repo_id'] or ''))}",
            f"status: {_yaml_quote(status)}",
        ]
        if era:
            fm_lines.append(f"era: {_yaml_quote(era)}")
        if audiences:
            fm_lines.append("audience: [" + ", ".join(str(a) for a in audiences) + "]")
        if node["provenance"]:
            fm_lines.append(f"provenance: {_yaml_quote(str(node['provenance']))}")
        fm_lines.append("tags: [" + ", ".join(tags) + "]")
        fm_lines.append("aliases: [" + _yaml_quote(str(node["title"])) + "]")
        fm_lines.append("---")

        out_edges = outgoing_by_id.get(nid, [])
        in_edges = incoming_by_id.get(nid, [])

        body_parts = ["\n".join(fm_lines), "", (node["body"] or f"# {node['title']}\n").strip()]

        if out_edges or in_edges:
            conn_lines = ["", "## Graph Connections", ""]
            if out_edges:
                by_rel: dict[str, list[str]] = defaultdict(list)
                for e in out_edges:
                    tgt = e["target_id"]
                    by_rel[e["relation"]].append(_wikilink(path_by_id[tgt], str(node_by_id[tgt]["title"])))
                for rel, links in sorted(by_rel.items()):
                    conn_lines.append(f"- **`→ {rel}`:** " + " · ".join(links))
            if in_edges:
                by_rel_in: dict[str, list[str]] = defaultdict(list)
                for e in in_edges:
                    src = e["source_id"]
                    by_rel_in[e["relation"]].append(_wikilink(path_by_id[src], str(node_by_id[src]["title"])))
                for rel, links in sorted(by_rel_in.items()):
                    conn_lines.append(f"- **`← {rel}`:** " + " · ".join(links))
            body_parts.append("\n".join(conn_lines))

        file_path.write_text("\n".join(body_parts).rstrip() + "\n", encoding="utf-8")

    # 2. Write Evidence Theme hubs and per-video Evidence quote cards.
    theme_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    video_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in evidence_rows:
        theme_groups[ev["theme"]].append(ev)
        video_groups[ev["video_id"]].append(ev)

    for theme, items in sorted(theme_groups.items()):
        rel = f"evidence/themes/theme-{_safe_slug(theme)}"
        fp = vault / f"{rel}.md"
        fp.parent.mkdir(parents=True, exist_ok=True)
        strata = sorted({str(i["stratum"]) for i in items})
        vids = sorted({str(i["video_id"]) for i in items})
        lines = [
            "---",
            f"id: {_yaml_quote(f'theme/{theme}')}",
            f"title: {_yaml_quote(f'Evidence Theme: {theme}')}",
            'type: "evidence-theme"',
            f"claim_count: {len(items)}",
            "tags: [type/evidence-theme, section/evidence, " + ", ".join(f"stratum/{s}" for s in strata) + "]",
            "---",
            "",
            f"# Evidence Theme: `{theme}`",
            "",
            f"**{len(items)} timestamped atomic claims** across {len(vids)} source videos (Strata {', '.join(strata)}).",
            "",
            "## Source Videos",
            "",
            " · ".join(
                _wikilink(f"evidence/videos/video-{_safe_slug(v)}", video_groups[v][0]["title"])
                for v in vids
            ),
            "",
            "## Claims & Verbatim Quotes",
            "",
        ]
        for item in items:
            vlink = _wikilink(f"evidence/videos/video-{_safe_slug(item['video_id'])}", item["video_id"])
            lines.append(
                f"- **`[{item['stratum']} · {item['epistemic_status']} · {item['era']}]`** {item['claim']} "
                f"({vlink} · [{item['timestamp']}]({item['url']}))"
            )
            if item["quote"]:
                lines.append(f"  > \"{item['quote']}\"")
        fp.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    for vid, items in sorted(video_groups.items()):
        rel = f"evidence/videos/video-{_safe_slug(vid)}"
        fp = vault / f"{rel}.md"
        fp.parent.mkdir(parents=True, exist_ok=True)
        title = str(items[0]["title"])
        stratum = str(items[0]["stratum"])
        era = str(items[0]["era"])
        themes = sorted({str(i["theme"]) for i in items})
        soul_links = [
            _wikilink(path_by_id[sid], str(node_by_id[sid]["title"]))
            for sid in video_to_soul_ids.get(vid, [])
            if sid in path_by_id
        ]
        lines = [
            "---",
            f"id: {_yaml_quote(f'video/{vid}')}",
            f"title: {_yaml_quote(title)}",
            'type: "evidence-video"',
            f"video_id: {_yaml_quote(vid)}",
            f"stratum: {_yaml_quote(stratum)}",
            f"era: {_yaml_quote(era)}",
            f"claim_count: {len(items)}",
            f"tags: [type/evidence-video, section/evidence, stratum/{stratum}, era/{era}]",
            "---",
            "",
            f"# {title}",
            "",
            f"- **YouTube:** https://www.youtube.com/watch?v={vid}",
            f"- **Stratum:** `{stratum}` | **Era:** `{era}` | **Upload date:** `{items[0]['upload_date'] or '—'}`",
            "- **Themes:** " + " · ".join(_wikilink(f"evidence/themes/theme-{_safe_slug(t)}", t) for t in themes),
        ]
        if soul_links:
            lines.append("- **Distilled into Soul nodes:** " + " · ".join(soul_links))
        lines.extend(["", "## Extracted Timestamped Claims", ""])
        for item in sorted(items, key=lambda x: str(x["timestamp"])):
            tlink = _wikilink(f"evidence/themes/theme-{_safe_slug(item['theme'])}", item["theme"])
            lines.append(
                f"### [{item['timestamp']}]({item['url']}) — `{item['category']}` (`{item['epistemic_status']}`)"
            )
            lines.append(f"{item['claim']} *(Theme: {tlink})*")
            if item["quote"]:
                lines.append(f"> \"{item['quote']}\"")
            lines.append("")
        fp.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    # 3. Write 00-Home.md Map of Content.
    repos = [n for n in node_rows if n["node_type"] == "repo"]
    soul_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for n in node_rows:
        if n["section"] == "soul":
            soul_by_type[n["node_type"]].append(n)

    home_lines = [
        "---",
        'title: "FreeMoCap Knowledge Graph — Home"',
        'type: "moc"',
        "tags: [home, freemocap]",
        "---",
        "",
        "# FreeMoCap Knowledge Graph (Obsidian Exploration Vault)",
        "",
        f"Generated directly from `knowledge.db`: **{len(node_rows)} knowledge nodes**, **{edge_count} directed graph edges**, and **{len(evidence_rows)} timestamped evidence claims**.",
        "",
        "> **Tip:** Press `Ctrl+G` to open **Graph View**! Pre-configured Skull palette colors highlight Repos (teal), Invariants (amber), Philosophy (violet), Concepts (green), Diagnostics (coral), Evidence Themes (cyan), and Historical nodes (muted slate). Clear `-tag:#stub` in Graph search if you want to reveal documentation stubs.",
        "",
        "## Polyrepo Hubs",
        "",
        *[f"- {_wikilink(path_by_id[r['id']], str(r['title']))} — {r['summary']}" for r in repos],
        "",
    ]
    for stype, heading in (
        ("invariant", "Non-Negotiable Engineering Invariants"),
        ("philosophy", "Mission, Governance & Philosophy"),
        ("concept", "Movement Science, Validation & Curriculum"),
        ("diagnostic", "Practical Diagnostics & Troubleshooting"),
        ("source", "Primary Source Cards"),
    ):
        items = soul_by_type.get(stype, [])
        if items:
            home_lines.extend([f"## {heading}", ""])
            for item in items:
                home_lines.append(f"- {_wikilink(path_by_id[item['id']], str(item['title']))}")
            home_lines.append("")

    if theme_groups:
        home_lines.extend(["## Evidence Themes (245 Timestamped Quotes)", ""])
        for theme, items in sorted(theme_groups.items()):
            home_lines.append(
                f"- {_wikilink(f'evidence/themes/theme-{_safe_slug(theme)}', theme)} ({len(items)} claims)"
            )
        home_lines.append("")

    (vault / "00-Home.md").write_text("\n".join(home_lines).rstrip() + "\n", encoding="utf-8")

    # 4. Write pre-configured .obsidian/graph.json and .obsidian/app.json.
    obs_dir = vault / ".obsidian"
    obs_dir.mkdir(parents=True, exist_ok=True)
    (obs_dir / "graph.json").write_text(json.dumps(_build_obsidian_graph_config(), indent=2) + "\n", encoding="utf-8")
    (obs_dir / "app.json").write_text(
        json.dumps(
            {
                "useMarkdownLinks": False,
                "newLinkFormat": "shortest",
                "showFrontmatter": True,
                "readableLineLength": True,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    total_notes = len(node_rows) + len(theme_groups) + len(video_groups) + 1
    return ObsidianExportStats(
        vault_dir=str(vault),
        node_notes=len(node_rows),
        evidence_theme_notes=len(theme_groups),
        evidence_video_notes=len(video_groups),
        total_notes=total_notes,
        edge_links=edge_count,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export FreeMoCap knowledge.db to an Obsidian vault.")
    parser.add_argument("--db", type=Path, default=None, help="Path to knowledge.db (defaults to bundled DB).")
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OBSIDIAN_VAULT_DIR,
        help=f"Output Obsidian vault folder (default: {DEFAULT_OBSIDIAN_VAULT_DIR}).",
    )
    parser.add_argument("--no-stubs", action="store_true", help="Exclude documentation stub nodes.")
    parser.add_argument("--no-evidence", action="store_true", help="Exclude evidence theme and video notes.")
    args = parser.parse_args(argv)

    stats = export_obsidian_vault(
        args.db,
        args.out,
        include_stubs=not args.no_stubs,
        include_evidence=not args.no_evidence,
    )
    print(json.dumps(stats.model_dump(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
