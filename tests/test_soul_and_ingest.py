"""Tests for the Soul knowledge graph, percolation, prompts, and ingestion helpers."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI

from freemocap_mcp import (
    DefaultLocalRuntimeProvider,
    KnowledgeIndex,
    create_mcp_asgi_app,
    export_obsidian_vault,
    mount_mcp_routes,
)
from freemocap_mcp.distill import (
    build_youtube_timestamp_url,
    canonicalize_claim,
    classify_era,
    classify_stratum,
    normalize_domain_terms,
)
from freemocap_mcp.ingest import ingest_discord_csv_dir, parse_vtt_to_timestamped_markdown
from freemocap_mcp.soul_graph import DEFAULT_SOUL_DIR, load_soul_graph


def test_vtt_deduplication_produces_clean_timestamped_markdown() -> None:
    sample_vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
Hello everybody and welcome

00:00:03.000 --> 00:00:05.000
Hello everybody and welcome to FreeMoCap

00:00:05.000 --> 00:00:07.000
to FreeMoCap State of the Skelly

00:00:42.000 --> 00:00:45.000
Here is the second paragraph
"""
    md, words = parse_vtt_to_timestamped_markdown(sample_vtt, paragraph_seconds=30.0)
    assert "[00:00:01] Hello everybody and welcome to FreeMoCap State of the Skelly" in md
    assert "[00:00:42] Here is the second paragraph" in md
    assert words == 15


def test_discord_csv_loader_groups_threads_without_usernames(tmp_path: Path) -> None:
    scrape_dir = tmp_path / "scrape"
    scrape_dir.mkdir()
    (scrape_dir / "messages.csv").write_text(
        "message_id,thread_id,author_id,timestamp,content\n"
        "1,t1,u100,2026-10-01T10:00:00Z,My calibration error is 4.5 px\n"
        "2,t1,u200,2026-10-01T10:05:00Z,Check board flatness and overlap\n"
        "3,t2,u300,2026-10-02T12:00:00Z,Which webcam works at 60 fps?\n",
        encoding="utf-8",
    )
    (scrape_dir / "threads.csv").write_text(
        "thread_id,thread_name\nt1,High reprojection error\nt2,Camera recommendations\n",
        encoding="utf-8",
    )
    (scrape_dir / "users.csv").write_text(
        "user_id,is_bot\nu100,false\nu200,false\nu300,false\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "discord_out"
    stats = ingest_discord_csv_dir(scrape_dir, out_dir)
    assert stats == {"total_messages": 3, "thread_count": 2}
    payload = json.loads((out_dir / "threads.json").read_text(encoding="utf-8"))
    assert payload["threads"][0]["title"] == "High reprojection error"
    assert payload["threads"][0]["message_count"] == 2
    assert "username" not in payload["threads"][0]["messages"][0]


def test_distill_normalizer_stratifier_and_canonicalizer() -> None:
    assert normalize_domain_terms("Freemo Cap uses a Charuko board with Skelly Cam and Qualysis") == (
        "FreeMoCap uses a ChArUco board with SkellyCam and Qualisys"
    )
    assert build_youtube_timestamp_url("VJrwao11HwA", "[00:38:06]") == "https://www.youtube.com/watch?v=VJrwao11HwA&t=2286s"
    assert classify_era("20260205", "2026 State of the Skelly", []) == "v2-2025-2026"
    assert classify_era("20160501", "NETI 2016", []) == "pre-2020-neuroscience"
    assert classify_stratum({"video_id": "VJrwao11HwA", "title": "2026 State of the Skelly", "playlists": []}) == "A"
    assert classify_stratum({"video_id": "qCC9H3csFxk", "title": "Validation dissertation", "playlists": []}) == "C"

    canon = canonicalize_claim(
        {
            "claim_id": "claim/test-1",
            "video_id": "VJrwao11HwA",
            "title": "Test",
            "timestamp": "00:01:05",
            "theme": "polyrepo-and-thin-core",
            "claim": "Freocap uses Skelly Forge.",
            "quote": "Freemo Cap works.",
        }
    )
    assert canon["theme"] == "v2-architecture-and-polyrepo"
    assert canon["url"] == "https://www.youtube.com/watch?v=VJrwao11HwA&t=65s"
    assert canon["claim"] == "FreeMoCap uses SkellyForge."


def test_obsidian_wikilinks_and_vault_export(tmp_path: Path) -> None:
    nodes, edges = load_soul_graph(DEFAULT_SOUL_DIR)
    assert len(nodes) >= 30
    gov = next(n for n in nodes if n["id"] == "philosophy/governance-and-sustainability")
    assert "soul/philosophy" in gov["metadata"]["tags"]
    assert any(
        e["source_id"] == "philosophy/governance-and-sustainability"
        and e["target_id"] == "philosophy/mission-and-open-science"
        and e["relation"] == "justified_by"
        for e in edges
    )

    vault_dir = tmp_path / "vault"
    stats = export_obsidian_vault(out_dir=vault_dir)
    assert stats.node_notes >= 200
    assert stats.evidence_theme_notes >= 10
    assert stats.edge_links >= 650
    assert (vault_dir / "00-Home.md").is_file()
    assert (vault_dir / ".obsidian" / "graph.json").is_file()
    assert (vault_dir / "repos" / "repo-skellycam.md").is_file()
    graph_cfg = json.loads((vault_dir / ".obsidian" / "graph.json").read_text(encoding="utf-8"))
    assert graph_cfg["search"] == "-tag:#stub"
    assert len(graph_cfg["colorGroups"]) >= 7
    home_text = (vault_dir / "00-Home.md").read_text(encoding="utf-8")
    assert "[[repos/repo-freemocap|" in home_text


def test_evidence_search_and_bitemporal_filters_in_bundled_db() -> None:
    idx = KnowledgeIndex()
    assert idx.available is True

    # Full-text evidence search surfaces exact timestamped quotes.
    vc_hits = idx.search_evidence("venture capital", limit=5)
    assert vc_hits
    assert any(h.video_id == "fx6aZ5qqpCk" and h.timestamp == "[00:44:28]" for h in vc_hits)

    # Bi-temporal & epistemic filters isolate superseded claims cleanly.
    superseded_hits = idx.search_evidence("", epistemic_status="superseded", limit=20)
    assert len(superseded_hits) >= 4
    assert all(h.epistemic_status == "superseded" for h in superseded_hits)

    # Verify supersedes graph edge exists on v2 evolution node.
    v2_node = idx.get_node("philosophy/commodity-hardware-and-v2-evolution")
    assert v2_node is not None
    assert any(r.relation == "supersedes" for r in v2_node.related)

    # Verify all five distillation strata (A-E) are indexed in the unified DB.
    stats = idx.stats()
    assert int(stats["evidence_count"]) >= 240
    for stratum in ("A", "B", "C", "D", "E"):
        assert idx.search_evidence("", stratum=stratum, limit=3), f"Missing evidence for Stratum {stratum}"

    # Spot-check signature findings across Strata B-E.
    assert any(h.video_id == "qCC9H3csFxk" for h in idx.search_evidence("Qualisys 30 mm", stratum="C", limit=5))
    assert any(h.video_id == "UQFn6wpkUSE" for h in idx.search_evidence("read-latest ring buffers", stratum="B", limit=5))
    assert any(h.video_id == "k4ItdwahO8o" for h in idx.search_evidence("autological", stratum="D", limit=5))
    assert any(h.video_id == "eVjpWXhVy-c" for h in idx.search_evidence("computation inference", stratum="E", limit=5))


def test_canonical_soul_graph_and_percolation_in_bundled_db() -> None:
    nodes, edges = load_soul_graph(DEFAULT_SOUL_DIR)
    assert len(nodes) >= 15
    assert len(edges) >= 25

    vibe_node = next(n for n in nodes if n["id"] == "philosophy/foundation-values-vibe-check")
    assert vibe_node["metadata"]["status"] == "vibe-check-only"
    assert vibe_node["provenance"] == "unfunded-proposal-vibe-check"

    idx = KnowledgeIndex()
    assert idx.available is True

    # Percolation: asking about skellytracker automatically surfaces Thin Core + underlying philosophy.
    tracker_ctx = idx.get_repo_context("skellytracker")
    assert tracker_ctx is not None
    gov_ids = {g["node_id"] for g in tracker_ctx.governing_nodes}
    assert "invariant/thin-core-standalone-subskellies" in gov_ids
    assert "philosophy/mission-and-open-science" in gov_ids

    inv_text = idx.format_invariants_resource()
    assert "Thin Core and Standalone Sub-Skellies" in inv_text
    assert "Fully Self-Describing Transport Messages" in inv_text
    assert "vibe check" in inv_text.lower()


async def test_streamable_http_prompts_invariants_and_percolation(tmp_path: Path) -> None:
    provider = DefaultLocalRuntimeProvider(log_dir=tmp_path / "logs", data_dir=tmp_path / "data")
    handle = create_mcp_asgi_app(provider, json_response=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with handle.lifespan():
            yield

    app = FastAPI(lifespan=lifespan)
    mount_mcp_routes(app, handle, path="/mcp")

    headers = {
        "Host": "127.0.0.1:8000",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            init = await client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "soul-test", "version": "1.0.0"},
                    },
                },
            )
            session_headers = {**headers, "mcp-session-id": init.headers["mcp-session-id"]}
            await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )

            prompts_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "prompts/list", "params": {}},
            )
            prompt_names = {p["name"] for p in prompts_resp.json()["result"]["prompts"]}
            assert prompt_names == {
                "troubleshoot_session",
                "evaluate_recording_quality",
                "contributor_briefing",
                "learn_freemocap",
            }

            prompt_get = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "prompts/get",
                    "params": {
                        "name": "contributor_briefing",
                        "arguments": {"repo_id": "skellytracker", "task_summary": "Add detector"},
                    },
                },
            )
            prompt_text = prompt_get.json()["result"]["messages"][0]["content"]["text"]
            assert "freemocap://invariants" in prompt_text
            assert "Whiteboard Defense" in prompt_text

            inv_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://invariants"},
                },
            )
            assert "Thin Core and Standalone Sub-Skellies" in inv_resp.json()["result"]["contents"][0]["text"]

            node_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "get_node", "arguments": {"node_id": "build/architecture"}},
                },
            )
            payload = node_resp.json()["result"].get("structuredContent") or json.loads(
                node_resp.json()["result"]["content"][0]["text"]
            )
            gov_ids = {g["node_id"] for g in payload.get("governing_context", [])}
            assert "invariant/thin-core-standalone-subskellies" in gov_ids

            ev_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "search_evidence",
                        "arguments": {"query": "maintainer energy", "stratum": "A", "limit": 5},
                    },
                },
            )
            ev_payload = ev_resp.json()["result"].get("structuredContent") or json.loads(
                ev_resp.json()["result"]["content"][0]["text"]
            )
            assert ev_payload["available"] is True
            assert ev_payload["count"] >= 1
            assert ev_payload["hits"][0]["timestamp"].startswith("[")

            graph_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://graph.json"},
                },
            )
            graph_data = json.loads(graph_resp.json()["result"]["contents"][0]["text"])
            assert graph_data["available"] is True
            assert graph_data["stats"]["node_count"] >= 200
            assert graph_data["stats"]["edge_count"] >= 650
