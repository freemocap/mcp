"""Typed Markdown parser for the human-navigable FreeMoCap Soul knowledge graph."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SOUL_NODE_TYPES = frozenset({"philosophy", "invariant", "concept", "diagnostic", "source"})
SOUL_EDGE_RELATIONS = (
    "governs",
    "justified_by",
    "explains",
    "troubleshoots",
    "derived_from",
    "supersedes",
    "related",
)

DEFAULT_SOUL_DIR = Path(__file__).resolve().parents[1] / "soul"


def _strip_comment(value: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(value):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (idx == 0 or value[idx - 1].isspace()):
            return value[:idx].rstrip()
    return value.rstrip()


def _parse_scalar(raw: str) -> Any:
    trimmed = raw.strip()
    if trimmed in {"", "null", "~"}:
        return None
    if trimmed == "true":
        return True
    if trimmed == "false":
        return False
    if re.fullmatch(r"-?\d+", trimmed):
        return int(trimmed)
    if re.fullmatch(r"-?\d+\.\d+", trimmed):
        return float(trimmed)
    if trimmed.startswith("[") and trimmed.endswith("]"):
        inner = trimmed[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    if (trimmed.startswith('"') and trimmed.endswith('"')) or (
        trimmed.startswith("'") and trimmed.endswith("'")
    ):
        return trimmed[1:-1]
    return trimmed


def parse_soul_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter supporting scalars, string lists, and source-citation maps."""
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$", raw_text)
    if match is None:
        return {}, raw_text.strip()

    fm_lines = match.group(1).splitlines()
    body = match.group(2).strip()
    data: dict[str, Any] = {}

    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        key_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not key_match:
            i += 1
            continue

        key = key_match.group(1)
        rest = _strip_comment(key_match.group(2))
        if rest:
            data[key] = _parse_scalar(rest)
            i += 1
            continue

        # Multi-line list (either strings `- foo` or list of flat mappings `- key: val`).
        items: list[Any] = []
        current_map: dict[str, Any] | None = None
        i += 1
        while i < len(fm_lines):
            sub = fm_lines[i]
            if not sub.strip() or sub.lstrip().startswith("#"):
                i += 1
                continue
            if not sub[0].isspace():
                break

            stripped = sub.strip()
            if stripped.startswith("- "):
                item_body = stripped[2:].strip()
                map_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", item_body)
                if map_match:
                    current_map = {map_match.group(1): _parse_scalar(_strip_comment(map_match.group(2)))}
                    items.append(current_map)
                else:
                    current_map = None
                    items.append(_parse_scalar(_strip_comment(item_body)))
            elif current_map is not None:
                prop_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", stripped)
                if prop_match:
                    current_map[prop_match.group(1)] = _parse_scalar(_strip_comment(prop_match.group(2)))
            i += 1
        data[key] = items

    return data, body


def _extract_first_paragraph(body: str) -> str:
    for block in re.split(r"\n\s*\n", body):
        trimmed = block.strip()
        if not trimmed or trimmed.startswith(("#", "```", "|", ">", "-")):
            continue
        plain = re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", trimmed))
        if len(plain) >= 20:
            return plain[:260]
    return ""


def _unwrap_wikilink(raw: str) -> str:
    """Extract target path/stem from an Obsidian `[[target|alias]]` wikilink or plain ID."""
    trimmed = raw.strip()
    if trimmed.startswith("[[") and trimmed.endswith("]]"):
        inner = trimmed[2:-2].strip()
        if "|" in inner:
            inner = inner.split("|", 1)[0].strip()
        if "#" in inner:
            inner = inner.split("#", 1)[0].strip()
        return inner.removesuffix(".md").strip()
    return trimmed


def load_soul_graph(soul_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load all typed Markdown Soul nodes and directed graph edges from `soul_dir`."""
    root = Path(soul_dir)
    if not root.is_dir():
        return [], []

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str]] = set()
    parsed_files: list[tuple[dict[str, Any], str, str, Path]] = []
    stem_to_node_id: dict[str, str] = {}
    rel_to_node_id: dict[str, str] = {}

    def add_edge(source_id: str, target_id: str, relation: str, metadata: dict[str, Any] | None = None) -> None:
        if not source_id or not target_id or source_id == target_id:
            return
        key = (source_id, target_id, relation)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edges.append(
            {
                "source_id": source_id,
                "target_id": target_id,
                "relation": relation,
                "metadata": metadata or {},
            }
        )

    for md_path in sorted(root.rglob("*.md")):
        if md_path.name.upper() == "README.MD" or md_path.name.startswith("_"):
            continue
        raw = md_path.read_text(encoding="utf-8")
        fm, body = parse_soul_frontmatter(raw)
        rel_posix = md_path.relative_to(root).as_posix()
        default_id = rel_posix.removesuffix(".md")

        node_id = str(fm.get("id") or default_id).strip()
        node_type = str(fm.get("type") or default_id.split("/")[0]).strip().lower()
        if node_type not in SOUL_NODE_TYPES:
            raise ValueError(f"Unsupported Soul node type {node_type!r} in {md_path}")

        stem_to_node_id[md_path.stem] = node_id
        rel_to_node_id[default_id] = node_id
        parsed_files.append((fm, body, rel_posix, md_path))

    def resolve_target(raw_target: str) -> str:
        cleaned = _unwrap_wikilink(raw_target)
        if cleaned in rel_to_node_id:
            return rel_to_node_id[cleaned]
        if cleaned in stem_to_node_id:
            return stem_to_node_id[cleaned]
        return cleaned

    for fm, body, rel_posix, md_path in parsed_files:
        default_id = rel_posix.removesuffix(".md")
        node_id = str(fm.get("id") or default_id).strip()
        node_type = str(fm.get("type") or default_id.split("/")[0]).strip().lower()

        h1_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
        title = str(fm.get("title") or (h1_match.group(1).strip() if h1_match else md_path.stem))
        audience = fm.get("audience") if isinstance(fm.get("audience"), list) else ["user", "developer", "ai"]
        repos = fm.get("repos") if isinstance(fm.get("repos"), list) else []
        primary_repo = str(repos[0]) if repos else "freemocap"
        summary = str(fm.get("summary") or _extract_first_paragraph(body))
        provenance = str(fm.get("provenance") or "canonical")
        status = str(fm.get("status") or "active")
        era = str(fm.get("era") or "v2-2025-2026")
        sources = fm.get("sources") if isinstance(fm.get("sources"), list) else []
        raw_tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []
        tags = [str(t).lstrip("#") for t in raw_tags] or [f"soul/{node_type}", f"era/{era}", f"status/{status}"]

        nodes.append(
            {
                "id": node_id,
                "title": title,
                "node_type": node_type,
                "section": "soul",
                "repo_id": primary_repo,
                "audience": [str(a) for a in audience],
                "route": f"/soul/{node_id}",
                "source_path": f"soul/{rel_posix}",
                "provenance": provenance,
                "is_stub": False,
                "summary": summary,
                "body": body,
                "metadata": {
                    "status": status,
                    "era": era,
                    "repos": [str(r) for r in repos],
                    "tags": tags,
                    "sources": sources,
                },
            }
        )

        # Link node to each repo it covers (as governs for invariants/philosophy, or belongs_to otherwise).
        for repo_id in repos:
            target_repo = f"repo/{repo_id}"
            if node_type in {"invariant", "philosophy"}:
                add_edge(node_id, target_repo, "governs")
            else:
                add_edge(node_id, target_repo, "belongs_to")

        for relation in SOUL_EDGE_RELATIONS:
            targets = fm.get(relation)
            if isinstance(targets, str):
                targets = [targets]
            if isinstance(targets, list):
                for target in targets:
                    if isinstance(target, str) and target.strip():
                        add_edge(node_id, resolve_target(target), relation)

    nodes.sort(key=lambda n: n["id"])
    edges.sort(key=lambda e: (e["source_id"], e["relation"], e["target_id"]))
    return nodes, edges


def merge_soul_into_corpus(corpus: dict[str, Any], soul_dir: Path | None) -> dict[str, Any]:
    """Return a merged copy of a federated docs corpus augmented with Soul nodes & edges."""
    if soul_dir is None or not Path(soul_dir).is_dir():
        return corpus

    soul_nodes, soul_edges = load_soul_graph(Path(soul_dir))
    if not soul_nodes and not soul_edges:
        return corpus

    merged_nodes_by_id = {n["id"]: n for n in corpus.get("nodes", [])}
    for node in soul_nodes:
        merged_nodes_by_id[node["id"]] = node

    merged_edges: list[dict[str, Any]] = list(corpus.get("edges", []))
    seen = {(e["source_id"], e["target_id"], e["relation"]) for e in merged_edges}
    for edge in soul_edges:
        key = (edge["source_id"], edge["target_id"], edge["relation"])
        if key not in seen:
            seen.add(key)
            merged_edges.append(edge)

    merged_nodes = sorted(merged_nodes_by_id.values(), key=lambda n: n["id"])
    merged_edges.sort(key=lambda e: (e["source_id"], e["relation"], e["target_id"]))

    result = dict(corpus)
    result["nodes"] = merged_nodes
    result["edges"] = merged_edges
    result["soul_node_count"] = len(soul_nodes)
    # Keep deterministic content hash updated when Soul nodes are merged.
    stable_meta = json.dumps({"nodes": len(merged_nodes), "edges": len(merged_edges), "soul": len(soul_nodes)})
    result["soul_summary"] = stable_meta
    return result
