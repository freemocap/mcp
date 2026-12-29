"""Tests for SQLite FTS5 + directed graph knowledge compiler and query client."""

from __future__ import annotations

from pathlib import Path

from freemocap_mcp.knowledge import (
    BUNDLED_KNOWLEDGE_DB_PATH,
    KnowledgeIndex,
    compile_corpus_to_sqlite,
)


def _sample_corpus() -> dict:
    return {
        "schema_version": 1,
        "source_site": "https://docs.freemocap.org",
        "corpus_sha256": "abc123",
        "repos": [
            {
                "id": "skellycam",
                "name": "SkellyCam",
                "tier": "pantheon",
                "emoji": "📸",
                "responsibility": "Cameras and video",
                "domain": "Camera device interaction",
                "repo": "https://github.com/freemocap/skellycam",
                "route": "/skellycam/intro",
                "docs_path": "skellycam-docs/docs",
                "ref": "main",
                "consumes": [],
                "produces": ["synchronized_frame_packages"],
            },
            {
                "id": "skellytracker",
                "name": "SkellyTracker",
                "tier": "pantheon",
                "emoji": "🔭",
                "responsibility": "Single-camera 2D tracking",
                "domain": "Image analysis",
                "repo": "https://github.com/freemocap/skellytracker",
                "route": "/skellytracker/",
                "docs_path": None,
                "ref": "main",
                "consumes": ["synchronized_frame_packages"],
                "produces": ["keypoint_observations"],
            },
        ],
        "nodes": [
            {
                "id": "repo/skellycam",
                "title": "SkellyCam — Repository Overview",
                "node_type": "repo",
                "section": "repos",
                "repo_id": "skellycam",
                "audience": ["developer", "user", "ai"],
                "route": "/skellycam/intro",
                "source_path": "data/repos.yml",
                "provenance": "canonical",
                "is_stub": False,
                "summary": "Cameras and video capture",
                "body": "# SkellyCam\nHandles synchronized capture and skellycam-rust backends.",
                "metadata": {},
            },
            {
                "id": "repo/skellytracker",
                "title": "SkellyTracker — Repository Overview",
                "node_type": "repo",
                "section": "repos",
                "repo_id": "skellytracker",
                "audience": ["developer", "user", "ai"],
                "route": "/skellytracker/",
                "source_path": "data/repos.yml",
                "provenance": "canonical",
                "is_stub": False,
                "summary": "2D detection and keypoint mappings",
                "body": "# SkellyTracker\nProduces keypoint observations.",
                "metadata": {},
            },
            {
                "id": "concepts/calibration",
                "title": "Why calibration matters",
                "node_type": "concept",
                "section": "concepts",
                "repo_id": "freemocap",
                "audience": ["student", "user", "developer"],
                "route": "/concepts/calibration",
                "source_path": "concepts/calibration.md",
                "provenance": "ai-generated",
                "is_stub": False,
                "summary": "ChArUco calibration aligns multiple cameras into a shared 3D frame.",
                "body": "Calibration solves camera intrinsics and extrinsics using a ChArUco board.",
                "metadata": {},
            },
            {
                "id": "invariant/standalone-subskellies",
                "title": "Standalone sub-skellies invariant",
                "node_type": "invariant",
                "section": "soul",
                "repo_id": "freemocap",
                "audience": ["developer", "ai"],
                "route": None,
                "source_path": "soul/invariants/standalone.md",
                "provenance": "canonical",
                "is_stub": False,
                "summary": "Sub-skellies never import one another or Core.",
                "body": "SkellyCam, SkellyTracker, and SkellyForge remain independently usable.",
                "metadata": {},
            },
            {
                "id": "skellytracker/index",
                "title": "SkellyTracker stub",
                "node_type": "stub",
                "section": "stub",
                "repo_id": "skellytracker",
                "audience": ["developer"],
                "route": "/skellytracker/",
                "source_path": "stub-docs/skellytracker/index.md",
                "provenance": "ai-generated",
                "is_stub": True,
                "summary": "Placeholder stub for SkellyTracker",
                "body": "Stub documentation for SkellyTracker.",
                "metadata": {},
            },
        ],
        "edges": [
            {
                "source_id": "repo/skellycam",
                "target_id": "repo/skellytracker",
                "relation": "feeds_data_to",
                "metadata": {"artifact": "synchronized_frame_packages"},
            },
            {
                "source_id": "invariant/standalone-subskellies",
                "target_id": "repo/skellycam",
                "relation": "governs",
                "metadata": {},
            },
            {
                "source_id": "skellytracker/index",
                "target_id": "repo/skellytracker",
                "relation": "belongs_to",
                "metadata": {},
            },
        ],
    }


def test_compile_search_filters_punctuation_and_graph_traversal(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    stats = compile_corpus_to_sqlite(_sample_corpus(), db_path)
    assert stats.repo_count == 2
    assert stats.node_count == 5
    assert stats.edge_count == 3

    idx = KnowledgeIndex(db_path)
    assert idx.available is True

    # Punctuation / hyphenated FTS5 safety.
    hyphen_hits = idx.search("skellycam-rust C++ / weird:query")
    assert any(h.id == "repo/skellycam" for h in hyphen_hits)

    # Audience + node_type filter.
    student_hits = idx.search("ChArUco calibration", audience="student", node_type="concept")
    assert [h.id for h in student_hits] == ["concepts/calibration"]

    # Stub exclusion by default vs explicit inclusion.
    no_stubs = idx.search("Placeholder stub", include_stubs=False)
    assert all(not h.is_stub for h in no_stubs)
    with_stubs = idx.search("Placeholder stub", include_stubs=True)
    assert any(h.id == "skellytracker/index" for h in with_stubs)

    # Graph traversal on repo context (upstream/downstream + governing invariants).
    cam_ctx = idx.get_repo_context("skellycam")
    assert cam_ctx is not None
    assert cam_ctx.downstream_repos == [
        {
            "repo_id": "skellytracker",
            "title": "SkellyTracker — Repository Overview",
            "artifact": "synchronized_frame_packages",
        }
    ]
    assert [g["node_id"] for g in cam_ctx.governing_nodes] == ["invariant/standalone-subskellies"]

    node = idx.get_node("repo/skellycam", include_related=True)
    assert node is not None
    relations = {(r.direction, r.relation, r.node_id) for r in node.related}
    assert ("outgoing", "feeds_data_to", "repo/skellytracker") in relations
    assert ("incoming", "governs", "invariant/standalone-subskellies") in relations

    polyrepo_map = idx.format_polyrepo_map()
    assert "SkellyCam" in polyrepo_map
    assert "synchronized_frame_packages" in polyrepo_map


def test_bundled_federated_knowledge_db() -> None:
    assert BUNDLED_KNOWLEDGE_DB_PATH.is_file()
    idx = KnowledgeIndex()
    meta = idx.stats()
    assert meta["available"] is True
    assert int(meta["repo_count"]) >= 9
    assert int(meta["node_count"]) >= 100

    calib = idx.get_node("concepts/calibration")
    assert calib is not None
    assert "ChArUco" in calib.body

    arch = idx.get_node("build/architecture")
    assert arch is not None
    assert "Electron" in arch.body

    cam_ctx = idx.get_repo_context("skellycam")
    assert cam_ctx is not None
    assert any(d["repo_id"] == "skellytracker" for d in cam_ctx.downstream_repos)
    assert any(not doc["is_stub"] for doc in cam_ctx.docs)
