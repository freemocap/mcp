"""Read-only MCP tools and resources backed by KnowledgeIndex (SQLite FTS5 + graph)."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

from mcp.server.fastmcp import FastMCP

from freemocap_mcp.knowledge import KnowledgeIndex


def _unavailable_payload(index: KnowledgeIndex) -> dict[str, Any]:
    return {
        "available": False,
        "error": (
            "Knowledge index database is not available. Build it with "
            "`python -m freemocap_mcp.knowledge --docs-repo <path-to-freemocap.github.io>`."
        ),
        "db_path": str(index.db_path) if index.db_path is not None else None,
    }


def _render_node_resource(index: KnowledgeIndex, node_id: str) -> str:
    if not index.available:
        return "Knowledge index database is not available."
    detail = index.get_node(node_id, include_related=True)
    if detail is None:
        return f"Knowledge node not found: `{node_id}`."

    lines = [
        f"# {detail.title}",
        "",
        f"- **ID:** `{detail.id}`",
        f"- **Type:** `{detail.node_type}` | **Section:** `{detail.section}` | **Repo:** `{detail.repo_id or '—'}`",
        f"- **Audience:** {', '.join(detail.audience) if detail.audience else '—'}",
        f"- **Route:** `{detail.route or '—'}` | **Source:** `{detail.source_path or '—'}`",
    ]
    if detail.provenance:
        lines.append(f"- **Provenance:** `{detail.provenance}`")
    lines.extend(["", detail.body])

    if detail.related:
        lines.extend(["", "## Related Nodes"])
        for rel in detail.related[:20]:
            arrow = "->" if rel.direction == "outgoing" else "<-"
            lines.append(f"- `{arrow} {rel.relation}` `{rel.node_id}` ({rel.title})")

    return "\n".join(lines)


def register_knowledge_tools(mcp: FastMCP, index: KnowledgeIndex) -> None:
    """Register federated docs/graph search tools and freemocap:// knowledge resources."""

    @mcp.tool()
    def search_knowledge(
        query: str,
        audience: str | None = None,
        node_type: str | None = None,
        repo: str | None = None,
        include_stubs: bool = False,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search FreeMoCap federated docs, concepts, architecture, and repo overview nodes.

        Optional filters:
        - audience: user, student, developer, ai
        - node_type: guide, reference, concept, architecture, proposal, repo, stub
        - repo: freemocap, skellycam, skellytracker, skellyforge, skellyblender, skellylogs, ...
        """
        if not index.available:
            return _unavailable_payload(index)

        hits = index.search(
            query,
            audience=audience,
            node_type=node_type,
            repo=repo,
            include_stubs=include_stubs,
            limit=limit,
        )
        inferred_repo = repo or (hits[0].repo_id if hits else None)
        governing = index.get_governing_context(repo_id=inferred_repo, limit=6) if inferred_repo else []
        return {
            "available": True,
            "query": query,
            "count": len(hits),
            "hits": [hit.model_dump() for hit in hits],
            "governing_context": governing,
        }

    @mcp.tool()
    def search_evidence(
        query: str = "",
        stratum: str | None = None,
        era: str | None = None,
        epistemic_status: str | None = None,
        category: str | None = None,
        theme: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search timestamped atomic evidence claims and verbatim quotes from FreeMoCap talks and sources.

        Use `search_knowledge` first for canonical docs and Soul syntheses; use `search_evidence`
        to drill down to primary quotes with exact YouTube timestamps and bi-temporal metadata.

        Optional filters:
        - stratum: A (Mission/Org), B (v2 Engineering), C (Science/Validation), D (Workflows/Q&A), E (Historical)
        - era: pre-2020-neuroscience, v0-2021-2022, v1-2023-2025, v2-2025-2026
        - epistemic_status: active, historical, superseded, vibe-check-only
        - category: mission_value, architectural_invariant, design_rationale, scientific_concept, practical_diagnostic, origin_biography
        - theme: canonical theme slug (e.g. foundation-governance, sustainability-model, v2-architecture-and-polyrepo)
        """
        if not index.available:
            return _unavailable_payload(index)

        hits = index.search_evidence(
            query,
            stratum=stratum,
            era=era,
            epistemic_status=epistemic_status,
            category=category,
            theme=theme,
            limit=limit,
        )
        return {
            "available": True,
            "query": query,
            "count": len(hits),
            "hits": [hit.model_dump() for hit in hits],
        }

    @mcp.tool()
    def get_node(
        node_id: str,
        include_related: bool = True,
        max_chars: int = 24_000,
    ) -> dict[str, Any]:
        """Read a full FreeMoCap knowledge node by ID along with its linked graph neighbors."""
        if not index.available:
            return _unavailable_payload(index)

        detail = index.get_node(node_id, include_related=include_related, max_chars=max_chars)
        if detail is None:
            return {"available": True, "found": False, "node_id": node_id}
        governing = (
            index.get_governing_context(node_id=detail.id, repo_id=detail.repo_id, limit=6)
            if include_related
            else []
        )
        return {
            "available": True,
            "found": True,
            "node": detail.model_dump(),
            "governing_context": governing,
        }

    @mcp.tool()
    def get_repo_context(repo_id: str) -> dict[str, Any]:
        """Return a repository's role, data contracts, upstream/downstream links, and docs."""
        if not index.available:
            return _unavailable_payload(index)

        context = index.get_repo_context(repo_id)
        if context is None:
            return {"available": True, "found": False, "repo_id": repo_id}
        return {"available": True, "found": True, "repo": context.model_dump()}

    @mcp.resource("freemocap://map")
    def polyrepo_map_resource() -> str:
        """Polyrepo architecture map, data contracts, and indexed knowledge summary."""
        return index.format_polyrepo_map()

    @mcp.resource("freemocap://invariants")
    def invariants_resource() -> str:
        """Consolidated non-negotiable engineering invariants and guiding philosophy."""
        return index.format_invariants_resource()

    @mcp.resource("freemocap://graph.json")
    def graph_json_resource() -> str:
        """Full knowledge & Soul graph JSON (nodes, directed edges, degrees) for visual explorers."""
        return json.dumps(index.export_graph_payload(include_stubs=True), indent=2)

    @mcp.resource("freemocap://node/{node_id}")
    def node_resource_single(node_id: str) -> str:
        """Read a knowledge node by single-segment or percent-encoded ID."""
        return _render_node_resource(index, unquote(node_id))

    @mcp.resource("freemocap://node/{section}/{slug}")
    def node_resource_two_segment(section: str, slug: str) -> str:
        """Read a 2-segment knowledge node (e.g. freemocap://node/concepts/calibration)."""
        return _render_node_resource(index, f"{unquote(section)}/{unquote(slug)}")

    @mcp.resource("freemocap://node/{section}/{group}/{slug}")
    def node_resource_three_segment(section: str, group: str, slug: str) -> str:
        """Read a 3-segment knowledge node (e.g. freemocap://node/docs/start/installation)."""
        return _render_node_resource(index, f"{unquote(section)}/{unquote(group)}/{unquote(slug)}")
