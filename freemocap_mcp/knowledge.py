"""SQLite FTS5 + directed graph knowledge index and corpus compiler."""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from freemocap_mcp.distill import DEFAULT_EVIDENCE_DIR, load_claims_jsonl
from freemocap_mcp.soul_graph import DEFAULT_SOUL_DIR, merge_soul_into_corpus

KNOWLEDGE_DB_ENV_VAR = "FREEMOCAP_MCP_KNOWLEDGE_DB"
BUNDLED_KNOWLEDGE_DB_PATH = Path(__file__).parent / "data" / "knowledge.db"

_FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "do",
        "does",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "what",
        "when",
        "where",
        "why",
        "with",
    }
)

_SCHEMA_SQL = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE repos (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    tier TEXT,
    emoji TEXT,
    responsibility TEXT,
    domain TEXT,
    repo_url TEXT,
    route TEXT,
    docs_path TEXT,
    ref TEXT,
    consumes_json TEXT NOT NULL DEFAULT '[]',
    produces_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE nodes (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    node_type TEXT NOT NULL,
    section TEXT NOT NULL,
    repo_id TEXT,
    audience_json TEXT NOT NULL DEFAULT '[]',
    route TEXT,
    source_path TEXT,
    provenance TEXT,
    is_stub INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE edges (
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    relation TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (source_id, target_id, relation)
);

CREATE INDEX idx_nodes_type ON nodes(node_type);
CREATE INDEX idx_nodes_repo ON nodes(repo_id);
CREATE INDEX idx_nodes_section ON nodes(section);
CREATE INDEX idx_edges_source ON edges(source_id);
CREATE INDEX idx_edges_target ON edges(target_id);
CREATE INDEX idx_edges_relation ON edges(relation);

CREATE VIRTUAL TABLE nodes_fts USING fts5(
    id UNINDEXED,
    title,
    summary,
    body,
    repo_id,
    node_type,
    section,
    tokenize='porter unicode61'
);

CREATE TABLE evidence (
    claim_id TEXT PRIMARY KEY,
    video_id TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    upload_date TEXT NOT NULL DEFAULT '',
    timestamp TEXT NOT NULL DEFAULT '[00:00:00]',
    stratum TEXT NOT NULL,
    era TEXT NOT NULL,
    epistemic_status TEXT NOT NULL,
    category TEXT NOT NULL,
    theme TEXT NOT NULL,
    claim TEXT NOT NULL,
    quote TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_evidence_stratum ON evidence(stratum);
CREATE INDEX idx_evidence_era ON evidence(era);
CREATE INDEX idx_evidence_status ON evidence(epistemic_status);
CREATE INDEX idx_evidence_category ON evidence(category);
CREATE INDEX idx_evidence_theme ON evidence(theme);

CREATE VIRTUAL TABLE evidence_fts USING fts5(
    claim_id UNINDEXED,
    title,
    theme,
    claim,
    quote,
    category,
    era,
    epistemic_status,
    stratum,
    tokenize='porter unicode61'
);
"""


class BuildStats(BaseModel):
    """Summary returned after compiling a corpus JSON into SQLite."""

    db_path: str
    schema_version: int
    corpus_sha256: str | None = None
    repo_count: int
    node_count: int
    edge_count: int
    evidence_count: int = 0


class EvidenceHit(BaseModel):
    """Single timestamped atomic claim hit from KnowledgeIndex.search_evidence."""

    claim_id: str
    video_id: str
    title: str
    url: str
    upload_date: str = ""
    timestamp: str = "[00:00:00]"
    stratum: str
    era: str
    epistemic_status: str
    category: str
    theme: str
    claim: str
    quote: str = ""
    snippet: str = ""
    score: float = 0.0


class SearchHit(BaseModel):
    """Single ranked hit from KnowledgeIndex.search."""

    id: str
    title: str
    node_type: str
    section: str
    repo_id: str | None = None
    audience: list[str] = Field(default_factory=list)
    route: str | None = None
    is_stub: bool = False
    summary: str = ""
    snippet: str = ""
    score: float = 0.0


class RelatedNodeRef(BaseModel):
    """Directed graph neighbor attached to a node."""

    direction: str
    relation: str
    node_id: str
    title: str
    node_type: str
    repo_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NodeDetail(BaseModel):
    """Full knowledge node with optional graph neighbors."""

    id: str
    title: str
    node_type: str
    section: str
    repo_id: str | None = None
    audience: list[str] = Field(default_factory=list)
    route: str | None = None
    source_path: str | None = None
    provenance: str | None = None
    is_stub: bool = False
    summary: str = ""
    body: str = ""
    truncated: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    related: list[RelatedNodeRef] = Field(default_factory=list)


class RepoContext(BaseModel):
    """Structured developer/agent briefing for one FreeMoCap repository."""

    id: str
    name: str
    tier: str | None = None
    emoji: str | None = None
    responsibility: str | None = None
    domain: str | None = None
    repo_url: str | None = None
    route: str | None = None
    docs_path: str | None = None
    ref: str | None = None
    consumes: list[str] = Field(default_factory=list)
    produces: list[str] = Field(default_factory=list)
    upstream_repos: list[dict[str, Any]] = Field(default_factory=list)
    downstream_repos: list[dict[str, Any]] = Field(default_factory=list)
    governing_nodes: list[dict[str, Any]] = Field(default_factory=list)
    docs: list[dict[str, Any]] = Field(default_factory=list)


def resolve_default_knowledge_db() -> Path | None:
    """Resolve the active knowledge SQLite DB from env override or bundled package data."""
    env_path = os.environ.get(KNOWLEDGE_DB_ENV_VAR)
    if env_path:
        candidate = Path(env_path)
        return candidate if candidate.is_file() else None
    if BUNDLED_KNOWLEDGE_DB_PATH.is_file():
        return BUNDLED_KNOWLEDGE_DB_PATH
    return None


def _build_fts_queries(raw_query: str) -> list[str]:
    tokens = [tok.lower() for tok in _FTS_TOKEN_RE.findall(raw_query)]
    if not tokens:
        return []
    meaningful = [tok for tok in tokens if tok not in _STOPWORDS] or tokens
    quoted_and = " AND ".join(f'"{tok}"*' if len(tok) >= 3 else f'"{tok}"' for tok in meaningful)
    if len(meaningful) == 1:
        return [quoted_and]
    quoted_or = " OR ".join(f'"{tok}"*' if len(tok) >= 3 else f'"{tok}"' for tok in meaningful)
    return [quoted_and, quoted_or]


def compile_corpus_to_sqlite(
    corpus: dict[str, Any],
    db_path: Path,
    *,
    soul_dir: Path | None = None,
    evidence_dir: Path | None = None,
) -> BuildStats:
    """Compile a JSON knowledge corpus (plus optional Soul graph and evidence ledger) into SQLite."""
    corpus = merge_soul_into_corpus(corpus, soul_dir)
    resolved_evidence_dir = evidence_dir
    if resolved_evidence_dir is None and soul_dir is not None:
        candidate = Path(soul_dir) / "evidence"
        if candidate.is_dir():
            resolved_evidence_dir = candidate
    evidence_claims = load_claims_jsonl(resolved_evidence_dir) if resolved_evidence_dir is not None else []
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    repos = corpus.get("repos", [])
    nodes = corpus.get("nodes", [])
    edges = corpus.get("edges", [])
    schema_version = int(corpus.get("schema_version", 1))
    corpus_sha256 = corpus.get("corpus_sha256")
    source_site = corpus.get("source_site", "https://docs.freemocap.org")

    fd, tmp_name = tempfile.mkstemp(prefix=".knowledge_", suffix=".db.tmp", dir=str(target.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            conn.executescript(_SCHEMA_SQL)

            meta_rows = {
                "schema_version": str(schema_version),
                "source_site": str(source_site),
                "built_at": datetime.now(tz=UTC).isoformat(),
                "corpus_sha256": str(corpus_sha256 or ""),
                "repo_count": str(len(repos)),
                "node_count": str(len(nodes)),
                "edge_count": str(len(edges)),
                "evidence_count": str(len(evidence_claims)),
            }
            conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta_rows.items())

            for repo in repos:
                conn.execute(
                    """
                    INSERT INTO repos (
                        id, name, tier, emoji, responsibility, domain,
                        repo_url, route, docs_path, ref, consumes_json, produces_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        repo["id"],
                        repo.get("name", repo["id"]),
                        repo.get("tier"),
                        repo.get("emoji"),
                        repo.get("responsibility"),
                        repo.get("domain"),
                        repo.get("repo"),
                        repo.get("route"),
                        repo.get("docs_path"),
                        repo.get("ref"),
                        json.dumps(repo.get("consumes") or []),
                        json.dumps(repo.get("produces") or []),
                    ),
                )

            for node in nodes:
                conn.execute(
                    """
                    INSERT INTO nodes (
                        id, title, node_type, section, repo_id, audience_json,
                        route, source_path, provenance, is_stub, summary, body, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node["id"],
                        node["title"],
                        node.get("node_type", "guide"),
                        node.get("section", "docs"),
                        node.get("repo_id"),
                        json.dumps(node.get("audience") or []),
                        node.get("route"),
                        node.get("source_path"),
                        node.get("provenance"),
                        1 if node.get("is_stub") else 0,
                        node.get("summary") or "",
                        node.get("body") or "",
                        json.dumps(node.get("metadata") or {}),
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO nodes_fts (id, title, summary, body, repo_id, node_type, section)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node["id"],
                        node["title"],
                        node.get("summary") or "",
                        node.get("body") or "",
                        node.get("repo_id") or "",
                        node.get("node_type", "guide"),
                        node.get("section", "docs"),
                    ),
                )

            for edge in edges:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO edges (source_id, target_id, relation, metadata_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        edge["source_id"],
                        edge["target_id"],
                        edge["relation"],
                        json.dumps(edge.get("metadata") or {}),
                    ),
                )

            for item in evidence_claims:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO evidence (
                        claim_id, video_id, title, url, upload_date, timestamp,
                        stratum, era, epistemic_status, category, theme, claim, quote
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["claim_id"],
                        item["video_id"],
                        item["title"],
                        item.get("url") or f"https://www.youtube.com/watch?v={item['video_id']}",
                        item.get("upload_date") or "",
                        item.get("timestamp") or "[00:00:00]",
                        item.get("stratum") or "A",
                        item.get("era") or "v2-2025-2026",
                        item.get("epistemic_status") or "active",
                        item.get("category") or "mission_value",
                        item.get("theme") or "general",
                        item["claim"],
                        item.get("quote") or "",
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO evidence_fts (
                        claim_id, title, theme, claim, quote, category, era, epistemic_status, stratum
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["claim_id"],
                        item["title"],
                        item.get("theme") or "general",
                        item["claim"],
                        item.get("quote") or "",
                        item.get("category") or "mission_value",
                        item.get("era") or "v2-2025-2026",
                        item.get("epistemic_status") or "active",
                        item.get("stratum") or "A",
                    ),
                )

            conn.execute("INSERT INTO nodes_fts(nodes_fts) VALUES('optimize')")
            conn.execute("INSERT INTO evidence_fts(evidence_fts) VALUES('optimize')")
            conn.commit()
        finally:
            conn.close()

        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    return BuildStats(
        db_path=str(target),
        schema_version=schema_version,
        corpus_sha256=corpus_sha256,
        repo_count=len(repos),
        node_count=len(nodes),
        edge_count=len(edges),
        evidence_count=len(evidence_claims),
    )


def build_from_docs_repo(
    docs_repo: Path,
    out_db: Path,
    *,
    local_workspace: Path | None = None,
    soul_dir: Path | None = DEFAULT_SOUL_DIR,
    evidence_dir: Path | None = None,
) -> BuildStats:
    """Run freemocap.github.io's exporter, merge optional Soul graph + evidence, and compile into SQLite."""
    exporter = Path(docs_repo) / "scripts" / "export-mcp-corpus.mjs"
    if not exporter.is_file():
        raise FileNotFoundError(f"Corpus exporter not found: {exporter}")

    with tempfile.TemporaryDirectory(prefix="fmc_mcp_corpus_") as tmp_dir:
        corpus_path = Path(tmp_dir) / "mcp-corpus.json"
        cmd = ["node", str(exporter), "--out", str(corpus_path)]
        if local_workspace is not None:
            cmd.extend(["--local-workspace", str(local_workspace)])
        subprocess.run(cmd, check=True)
        corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        return compile_corpus_to_sqlite(corpus, out_db, soul_dir=soul_dir, evidence_dir=evidence_dir)


class KnowledgeIndex:
    """Read-only SQLite FTS5 + directed graph query client."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = Path(db_path) if db_path is not None else resolve_default_knowledge_db()

    @property
    def db_path(self) -> Path | None:
        return self._db_path

    @property
    def available(self) -> bool:
        return self._db_path is not None and self._db_path.is_file()

    def _connect(self) -> sqlite3.Connection:
        if not self.available or self._db_path is None:
            raise FileNotFoundError(
                "Knowledge index database is not available. Build it with `python -m freemocap_mcp.knowledge`."
            )
        conn = sqlite3.connect(f"file:{self._db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn

    def stats(self) -> dict[str, Any]:
        if not self.available:
            return {"available": False, "db_path": str(self._db_path) if self._db_path else None}
        with self._connect() as conn:
            meta = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM meta")}
        return {"available": True, "db_path": str(self._db_path), **meta}

    def search(
        self,
        query: str,
        *,
        audience: str | None = None,
        node_type: str | None = None,
        repo: str | None = None,
        include_stubs: bool = False,
        limit: int = 10,
    ) -> list[SearchHit]:
        fts_queries = _build_fts_queries(query)
        if not fts_queries:
            return []

        bounded_limit = max(1, min(limit, 50))
        norm_audience = audience.strip().lower() if audience else None
        norm_type = node_type.strip().lower() if node_type else None
        norm_repo = repo.strip().lower() if repo else None

        with self._connect() as conn:
            for fts_expr in fts_queries:
                clauses = ["nodes_fts MATCH ?"]
                params: list[Any] = [fts_expr]
                if norm_type is not None:
                    clauses.append("LOWER(n.node_type) = ?")
                    params.append(norm_type)
                if norm_repo is not None:
                    clauses.append("LOWER(COALESCE(n.repo_id, '')) = ?")
                    params.append(norm_repo)
                if not include_stubs:
                    clauses.append("n.is_stub = 0")

                sql = f"""
                    SELECT
                        n.id, n.title, n.node_type, n.section, n.repo_id,
                        n.audience_json, n.route, n.is_stub, n.summary,
                        snippet(nodes_fts, 3, '[', ']', '...', 24) AS snippet,
                        bm25(nodes_fts, 0.0, 6.0, 3.0, 1.0, 2.0, 1.0, 1.0) AS rank
                    FROM nodes_fts
                    JOIN nodes n ON n.id = nodes_fts.id
                    WHERE {' AND '.join(clauses)}
                    ORDER BY rank
                    LIMIT ?
                """
                # Fetch extra candidates when post-filtering on JSON audience membership.
                fetch_limit = bounded_limit * 4 if norm_audience else bounded_limit
                rows = conn.execute(sql, [*params, fetch_limit]).fetchall()

                hits: list[SearchHit] = []
                for row in rows:
                    audiences = json.loads(row["audience_json"] or "[]")
                    if norm_audience and norm_audience not in [str(a).lower() for a in audiences]:
                        continue
                    hits.append(
                        SearchHit(
                            id=row["id"],
                            title=row["title"],
                            node_type=row["node_type"],
                            section=row["section"],
                            repo_id=row["repo_id"],
                            audience=audiences,
                            route=row["route"],
                            is_stub=bool(row["is_stub"]),
                            summary=row["summary"],
                            snippet=row["snippet"] or row["summary"],
                            score=round(-float(row["rank"]), 4),
                        )
                    )
                    if len(hits) >= bounded_limit:
                        break
                if hits:
                    return hits
        return []

    def search_evidence(
        self,
        query: str = "",
        *,
        stratum: str | None = None,
        era: str | None = None,
        epistemic_status: str | None = None,
        category: str | None = None,
        theme: str | None = None,
        limit: int = 10,
    ) -> list[EvidenceHit]:
        """Search timestamped atomic evidence claims with optional stratum/era/status/category filters."""
        if not self.available:
            return []

        bounded_limit = max(1, min(limit, 50))
        norm_stratum = stratum.strip().upper() if stratum else None
        norm_era = era.strip().lower() if era else None
        norm_status = epistemic_status.strip().lower() if epistemic_status else None
        norm_category = category.strip().lower() if category else None
        norm_theme = theme.strip().lower() if theme else None

        filter_clauses: list[str] = []
        filter_params: list[Any] = []
        if norm_stratum:
            filter_clauses.append("UPPER(e.stratum) = ?")
            filter_params.append(norm_stratum)
        if norm_era:
            filter_clauses.append("LOWER(e.era) = ?")
            filter_params.append(norm_era)
        if norm_status:
            filter_clauses.append("LOWER(e.epistemic_status) = ?")
            filter_params.append(norm_status)
        if norm_category:
            filter_clauses.append("LOWER(e.category) = ?")
            filter_params.append(norm_category)
        if norm_theme:
            filter_clauses.append("LOWER(e.theme) = ?")
            filter_params.append(norm_theme)

        with self._connect() as conn:
            has_table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'evidence'"
            ).fetchone()
            if has_table is None:
                return []

            cleaned_query = (query or "").strip()
            if not cleaned_query or cleaned_query == "*":
                where_sql = f"WHERE {' AND '.join(filter_clauses)}" if filter_clauses else ""
                rows = conn.execute(
                    f"""
                    SELECT e.*
                    FROM evidence e
                    {where_sql}
                    ORDER BY e.upload_date DESC, e.claim_id ASC
                    LIMIT ?
                    """,
                    [*filter_params, bounded_limit],
                ).fetchall()
                return [
                    EvidenceHit(
                        claim_id=row["claim_id"],
                        video_id=row["video_id"],
                        title=row["title"],
                        url=row["url"],
                        upload_date=row["upload_date"],
                        timestamp=row["timestamp"],
                        stratum=row["stratum"],
                        era=row["era"],
                        epistemic_status=row["epistemic_status"],
                        category=row["category"],
                        theme=row["theme"],
                        claim=row["claim"],
                        quote=row["quote"],
                        snippet=row["quote"] or row["claim"],
                        score=1.0,
                    )
                    for row in rows
                ]

            fts_queries = _build_fts_queries(cleaned_query)
            for fts_expr in fts_queries:
                clauses = ["evidence_fts MATCH ?", *filter_clauses]
                params: list[Any] = [fts_expr, *filter_params, bounded_limit]
                rows = conn.execute(
                    f"""
                    SELECT
                        e.*,
                        snippet(evidence_fts, 3, '[', ']', '...', 24) AS snippet,
                        bm25(evidence_fts, 0.0, 2.0, 3.0, 5.0, 4.0, 1.5, 1.0, 1.0, 0.5) AS rank
                    FROM evidence_fts
                    JOIN evidence e ON e.claim_id = evidence_fts.claim_id
                    WHERE {' AND '.join(clauses)}
                    ORDER BY rank
                    LIMIT ?
                    """,
                    params,
                ).fetchall()
                if rows:
                    return [
                        EvidenceHit(
                            claim_id=row["claim_id"],
                            video_id=row["video_id"],
                            title=row["title"],
                            url=row["url"],
                            upload_date=row["upload_date"],
                            timestamp=row["timestamp"],
                            stratum=row["stratum"],
                            era=row["era"],
                            epistemic_status=row["epistemic_status"],
                            category=row["category"],
                            theme=row["theme"],
                            claim=row["claim"],
                            quote=row["quote"],
                            snippet=row["snippet"] or row["quote"] or row["claim"],
                            score=round(-float(row["rank"]), 4),
                        )
                        for row in rows
                    ]
        return []

    def get_node(
        self,
        node_id: str,
        *,
        include_related: bool = True,
        max_chars: int = 24_000,
    ) -> NodeDetail | None:
        cleaned_id = node_id.strip().lstrip("/")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM nodes WHERE id = ?", (cleaned_id,)).fetchone()
            if row is None:
                return None

            related: list[RelatedNodeRef] = []
            if include_related:
                out_rows = conn.execute(
                    """
                    SELECT e.relation, e.metadata_json, n.id, n.title, n.node_type, n.repo_id
                    FROM edges e
                    JOIN nodes n ON n.id = e.target_id
                    WHERE e.source_id = ?
                    ORDER BY e.relation, n.id
                    LIMIT 40
                    """,
                    (cleaned_id,),
                ).fetchall()
                for rel_row in out_rows:
                    related.append(
                        RelatedNodeRef(
                            direction="outgoing",
                            relation=rel_row["relation"],
                            node_id=rel_row["id"],
                            title=rel_row["title"],
                            node_type=rel_row["node_type"],
                            repo_id=rel_row["repo_id"],
                            metadata=json.loads(rel_row["metadata_json"] or "{}"),
                        )
                    )

                in_rows = conn.execute(
                    """
                    SELECT e.relation, e.metadata_json, n.id, n.title, n.node_type, n.repo_id
                    FROM edges e
                    JOIN nodes n ON n.id = e.source_id
                    WHERE e.target_id = ?
                    ORDER BY e.relation, n.id
                    LIMIT 40
                    """,
                    (cleaned_id,),
                ).fetchall()
                for rel_row in in_rows:
                    related.append(
                        RelatedNodeRef(
                            direction="incoming",
                            relation=rel_row["relation"],
                            node_id=rel_row["id"],
                            title=rel_row["title"],
                            node_type=rel_row["node_type"],
                            repo_id=rel_row["repo_id"],
                            metadata=json.loads(rel_row["metadata_json"] or "{}"),
                        )
                    )

            body = row["body"] or ""
            budget = max(1_000, min(max_chars, 100_000))
            truncated = len(body) > budget
            if truncated:
                body = body[:budget].rstrip() + "\n\n...[truncated]"

            return NodeDetail(
                id=row["id"],
                title=row["title"],
                node_type=row["node_type"],
                section=row["section"],
                repo_id=row["repo_id"],
                audience=json.loads(row["audience_json"] or "[]"),
                route=row["route"],
                source_path=row["source_path"],
                provenance=row["provenance"],
                is_stub=bool(row["is_stub"]),
                summary=row["summary"],
                body=body,
                truncated=truncated,
                metadata=json.loads(row["metadata_json"] or "{}"),
                related=related,
            )

    def get_repo_context(self, repo_id: str) -> RepoContext | None:
        cleaned = repo_id.strip().lower()
        with self._connect() as conn:
            repo_row = conn.execute("SELECT * FROM repos WHERE LOWER(id) = ?", (cleaned,)).fetchone()
            if repo_row is None:
                return None

            canonical_id = repo_row["id"]
            repo_node_id = f"repo/{canonical_id}"

            upstream = [
                {
                    "repo_id": row["id"].removeprefix("repo/"),
                    "title": row["title"],
                    "artifact": json.loads(row["metadata_json"] or "{}").get("artifact"),
                }
                for row in conn.execute(
                    """
                    SELECT n.id, n.title, e.metadata_json
                    FROM edges e
                    JOIN nodes n ON n.id = e.source_id
                    WHERE e.target_id = ? AND e.relation = 'feeds_data_to'
                    ORDER BY n.id
                    """,
                    (repo_node_id,),
                ).fetchall()
            ]
            downstream = [
                {
                    "repo_id": row["id"].removeprefix("repo/"),
                    "title": row["title"],
                    "artifact": json.loads(row["metadata_json"] or "{}").get("artifact"),
                }
                for row in conn.execute(
                    """
                    SELECT n.id, n.title, e.metadata_json
                    FROM edges e
                    JOIN nodes n ON n.id = e.target_id
                    WHERE e.source_id = ? AND e.relation = 'feeds_data_to'
                    ORDER BY n.id
                    """,
                    (repo_node_id,),
                ).fetchall()
            ]

            governing = self.get_governing_context(repo_id=canonical_id, limit=12)

            doc_rows = conn.execute(
                """
                SELECT id, title, node_type, section, route, is_stub, summary
                FROM nodes
                WHERE repo_id = ? AND node_type != 'repo'
                ORDER BY is_stub ASC, section ASC, id ASC
                LIMIT 50
                """,
                (canonical_id,),
            ).fetchall()
            docs = [
                {
                    "node_id": row["id"],
                    "title": row["title"],
                    "node_type": row["node_type"],
                    "section": row["section"],
                    "route": row["route"],
                    "is_stub": bool(row["is_stub"]),
                    "summary": row["summary"],
                }
                for row in doc_rows
            ]

            return RepoContext(
                id=canonical_id,
                name=repo_row["name"],
                tier=repo_row["tier"],
                emoji=repo_row["emoji"],
                responsibility=repo_row["responsibility"],
                domain=repo_row["domain"],
                repo_url=repo_row["repo_url"],
                route=repo_row["route"],
                docs_path=repo_row["docs_path"],
                ref=repo_row["ref"],
                consumes=json.loads(repo_row["consumes_json"] or "[]"),
                produces=json.loads(repo_row["produces_json"] or "[]"),
                upstream_repos=upstream,
                downstream_repos=downstream,
                governing_nodes=governing,
                docs=docs,
            )

    def get_governing_context(
        self,
        *,
        node_id: str | None = None,
        repo_id: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Percolate active governing invariants and philosophy for a node or repository."""
        if not self.available:
            return []

        targets: list[str] = []
        if node_id:
            targets.append(node_id.strip().lstrip("/"))
        if repo_id:
            targets.append(f"repo/{repo_id.strip().lower()}")
        if not targets:
            return []

        collected: dict[str, dict[str, Any]] = {}
        with self._connect() as conn:
            # Direct governing edges (invariant/philosophy -> target) + justified_by (target -> philosophy).
            placeholders = ",".join("?" for _ in targets)
            direct_rows = conn.execute(
                f"""
                SELECT n.id, n.title, n.node_type, n.summary, e.relation
                FROM edges e
                JOIN nodes n ON n.id = e.source_id
                WHERE e.target_id IN ({placeholders})
                  AND e.relation IN ('governs', 'justified_by')
                UNION
                SELECT n.id, n.title, n.node_type, n.summary, e.relation
                FROM edges e
                JOIN nodes n ON n.id = e.target_id
                WHERE e.source_id IN ({placeholders})
                  AND e.relation = 'justified_by'
                """,
                [*targets, *targets],
            ).fetchall()

            for row in direct_rows:
                collected[row["id"]] = {
                    "node_id": row["id"],
                    "title": row["title"],
                    "node_type": row["node_type"],
                    "relation": row["relation"],
                    "summary": row["summary"],
                }

            # One-hop philosophy justification behind the discovered invariants.
            if collected:
                inv_ids = list(collected.keys())
                inv_ph = ",".join("?" for _ in inv_ids)
                phil_rows = conn.execute(
                    f"""
                    SELECT n.id, n.title, n.node_type, n.summary, e.relation
                    FROM edges e
                    JOIN nodes n ON n.id = e.target_id
                    WHERE e.source_id IN ({inv_ph})
                      AND e.relation = 'justified_by'
                    """,
                    inv_ids,
                ).fetchall()
                for row in phil_rows:
                    collected.setdefault(
                        row["id"],
                        {
                            "node_id": row["id"],
                            "title": row["title"],
                            "node_type": row["node_type"],
                            "relation": row["relation"],
                            "summary": row["summary"],
                        },
                    )

        ordered = sorted(
            collected.values(),
            key=lambda item: (0 if item["node_type"] == "invariant" else 1, item["node_id"]),
        )
        return ordered[:limit]

    def format_invariants_resource(self) -> str:
        """Render all canonical engineering invariants and philosophy nodes for freemocap://invariants."""
        if not self.available:
            return "# FreeMoCap Invariants & Philosophy\n\nKnowledge index not available."

        with self._connect() as conn:
            invariants = conn.execute(
                "SELECT id, title, summary, body, provenance, metadata_json FROM nodes WHERE node_type = 'invariant' ORDER BY id"
            ).fetchall()
            philosophies = conn.execute(
                "SELECT id, title, summary, provenance, metadata_json FROM nodes WHERE node_type = 'philosophy' ORDER BY id"
            ).fetchall()

        lines = [
            "# FreeMoCap Core Invariants & Philosophy",
            "",
            "Read this before proposing architectural changes, refactors, or PRs to any FreeMoCap repository.",
            "",
            "## Non-Negotiable Engineering Invariants",
            "",
        ]
        if not invariants:
            lines.append("*(No invariant nodes indexed yet.)*")
        for row in invariants:
            meta = json.loads(row["metadata_json"] or "{}")
            repos = ", ".join(f"`{r}`" for r in meta.get("repos") or []) or "`freemocap`"
            lines.append(f"### {row['title']} (`{row['id']}`)")
            lines.append(f"- **Applies to:** {repos}")
            if row["summary"]:
                lines.append(f"- **Rule:** {row['summary']}")
            lines.append("")

        lines.extend(["## Guiding Philosophy & Mission", ""])
        if not philosophies:
            lines.append("*(No philosophy nodes indexed yet.)*")
        for row in philosophies:
            meta = json.loads(row["metadata_json"] or "{}")
            status = meta.get("status", "active")
            note = " *(vibe check / values evidence only, not a funded plan)*" if status == "vibe-check-only" else ""
            lines.append(f"- **`{row['id']}` — {row['title']}**{note}: {row['summary']}")

        lines.append("")
        lines.append("Use `get_node(node_id)` to read the full rationale and cited video/doc provenance for any entry.")
        return "\n".join(lines)

    def export_graph_payload(self, *, include_stubs: bool = True) -> dict[str, Any]:
        """Export lightweight graph nodes and directed edges for force-directed visualization."""
        if not self.available:
            return {"available": False, "nodes": [], "edges": [], "stats": {}}

        with self._connect() as conn:
            node_rows = conn.execute(
                """
                SELECT id, title, node_type, section, repo_id, is_stub, summary, metadata_json
                FROM nodes
                ORDER BY id
                """
            ).fetchall()
            edge_rows = conn.execute(
                "SELECT source_id, target_id, relation FROM edges ORDER BY source_id, relation, target_id"
            ).fetchall()

        kept_nodes: list[dict[str, Any]] = []
        valid_ids: set[str] = set()
        for row in node_rows:
            if not include_stubs and row["is_stub"]:
                continue
            meta = json.loads(row["metadata_json"] or "{}")
            valid_ids.add(row["id"])
            kept_nodes.append(
                {
                    "id": row["id"],
                    "title": row["title"],
                    "node_type": row["node_type"],
                    "section": row["section"],
                    "repo_id": row["repo_id"],
                    "is_stub": bool(row["is_stub"]),
                    "status": str(meta.get("status") or "active"),
                    "era": str(meta.get("era") or ""),
                    "summary": row["summary"] or "",
                    "degree": 0,
                }
            )

        degree_by_id: dict[str, int] = {n["id"]: 0 for n in kept_nodes}
        kept_edges: list[dict[str, str]] = []
        for row in edge_rows:
            src, tgt = row["source_id"], row["target_id"]
            if src in valid_ids and tgt in valid_ids:
                kept_edges.append({"source": src, "target": tgt, "relation": row["relation"]})
                degree_by_id[src] += 1
                degree_by_id[tgt] += 1

        for node in kept_nodes:
            node["degree"] = degree_by_id[node["id"]]

        return {
            "available": True,
            "stats": {"node_count": len(kept_nodes), "edge_count": len(kept_edges)},
            "nodes": kept_nodes,
            "edges": kept_edges,
        }

    def format_polyrepo_map(self) -> str:
        if not self.available:
            return (
                "# FreeMoCap Polyrepo Map\n\n"
                "Knowledge index not built yet. Run `python -m freemocap_mcp.knowledge --docs-repo <path>`."
            )

        with self._connect() as conn:
            meta = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM meta")}
            repos = conn.execute("SELECT * FROM repos ORDER BY CASE tier WHEN 'core' THEN 0 WHEN 'pantheon' THEN 1 ELSE 2 END, id").fetchall()
            section_counts = conn.execute(
                "SELECT section, COUNT(*) AS cnt FROM nodes WHERE is_stub = 0 GROUP BY section ORDER BY section"
            ).fetchall()

        evidence_cnt = int(meta.get("evidence_count") or 0)
        lines = [
            "# FreeMoCap Polyrepo Architecture Map",
            "",
            f"- **Source:** {meta.get('source_site', 'https://docs.freemocap.org')}",
            f"- **Indexed nodes:** {meta.get('node_count', '0')} | **Edges:** {meta.get('edge_count', '0')}"
            + (f" | **Evidence claims:** {evidence_cnt}" if evidence_cnt else ""),
            "- **Non-stub sections:** "
            + ", ".join(f"{row['section']} ({row['cnt']})" for row in section_counts),
            "",
            "| Repo | Tier | Responsibility | Consumes | Produces |",
            "| --- | --- | --- | --- | --- |",
        ]
        for repo in repos:
            consumes = ", ".join(json.loads(repo["consumes_json"] or "[]")) or "—"
            produces = ", ".join(json.loads(repo["produces_json"] or "[]")) or "—"
            emoji = f"{repo['emoji']} " if repo["emoji"] else ""
            lines.append(
                f"| {emoji}`{repo['id']}` ({repo['name']}) | {repo['tier'] or '—'} | "
                f"{repo['responsibility'] or '—'} | {consumes} | {produces} |"
            )

        lines.extend(
            [
                "",
                "Use `get_repo_context(repo_id)` for any repository's boundaries, data contracts, and docs, "
                "or `search_knowledge(query)` to search guides, concepts, and architecture notes.",
            ]
        )
        return "\n".join(lines)

    def format_llms_txt(self, *, public_base_url: str = "https://freemocap.org") -> str:
        """Render a standards-compliant llms.txt index aligned with freemocap.org/mcp."""
        base = public_base_url.rstrip("/")
        mcp_url = f"{base}/mcp"
        ui_url = f"{base}/mcp/ui"

        if not self.available:
            return (
                "# FreeMoCap\n\n"
                "> Free, open-source (AGPL), research-grade markerless 3D human motion capture "
                "stewarded by the 501(c)(3) FreeMoCap Foundation.\n\n"
                f"- MCP Streamable HTTP endpoint: {mcp_url}\n"
                f"- Interactive Portal & Graph Explorer: {ui_url}\n"
            )

        with self._connect() as conn:
            meta = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM meta")}
            repos = conn.execute(
                "SELECT id, name, responsibility, repo_url FROM repos "
                "ORDER BY CASE tier WHEN 'core' THEN 0 WHEN 'pantheon' THEN 1 ELSE 2 END, id"
            ).fetchall()
            invariants = conn.execute(
                "SELECT id, title, summary FROM nodes WHERE node_type = 'invariant' ORDER BY id"
            ).fetchall()
            philosophies = conn.execute(
                "SELECT id, title, summary, metadata_json FROM nodes WHERE node_type = 'philosophy' ORDER BY id"
            ).fetchall()
            concepts = conn.execute(
                "SELECT id, title, summary FROM nodes WHERE section = 'soul' AND node_type = 'concept' ORDER BY id"
            ).fetchall()
            diagnostics = conn.execute(
                "SELECT id, title, summary FROM nodes WHERE section = 'soul' AND node_type = 'diagnostic' ORDER BY id"
            ).fetchall()

        lines = [
            "# FreeMoCap",
            "",
            "> Free, open-source (AGPL), research-grade markerless 3D motion capture software and curriculum "
            "stewarded by the 501(c)(3) FreeMoCap Foundation. Built as a measurement-defined boundary object "
            "uniting movement science, biomechanics, physical therapy & rehabilitation, athletics, robotics, "
            "education, and animation with commodity webcams (not yet FDA-cleared; pursuing FDA 510(k) "
            "clearance as a long-term goal).",
            "",
            f"- **Live MCP Server (Streamable HTTP):** {mcp_url}",
            f"- **Interactive Human Portal & Force-Directed Graph:** {ui_url}",
            f"- **Federated Documentation Hub:** {meta.get('source_site', 'https://docs.freemocap.org')}",
            f"- **Indexed Knowledge:** {meta.get('node_count', '0')} nodes, {meta.get('edge_count', '0')} directed edges, "
            f"{meta.get('evidence_count', '0')} timestamped primary evidence quotes",
            "",
            "## Connecting via Model Context Protocol (MCP)",
            "",
            "Point any Streamable HTTP MCP client (Antigravity, Cursor, Claude, VS Code, MCP Inspector) at:",
            f"- `{mcp_url}` (public knowledge-only: `search_knowledge`, `search_evidence`, `get_node`, `get_repo_context`)",
            "- Key MCP resources: `freemocap://map`, `freemocap://invariants`, `freemocap://graph.json`, `freemocap://node/{section}/{slug}`",
            "- Local desktop installation (`freemocap-mcp` CLI over `stdio` or mounted inside FreeMoCap v2 at `/mcp`) adds read-only `skellylogs` and `~/freemocap_data` calibration/recording diagnostics.",
            "",
            "## Polyrepo Architecture",
            "",
        ]
        for r in repos:
            url = r["repo_url"] or f"https://github.com/freemocap/{r['id']}"
            lines.append(f"- [{r['name']} (`{r['id']}`)]({url}): {r['responsibility'] or ''}")

        lines.extend(["", "## Non-Negotiable Engineering Invariants (Read Before Contributing)", ""])
        for inv in invariants:
            lines.append(f"- `{inv['id']}` — **{inv['title']}**: {inv['summary']}")

        lines.extend(["", "## Mission, Philosophy & Governance", ""])
        for phil in philosophies:
            pmeta = json.loads(phil["metadata_json"] or "{}")
            note = " *(values vibe-check only, not a funded plan)*" if pmeta.get("status") == "vibe-check-only" else ""
            lines.append(f"- `{phil['id']}` — **{phil['title']}**{note}: {phil['summary']}")

        lines.extend(["", "## Movement Science, Validation & Curriculum", ""])
        for c in concepts:
            lines.append(f"- `{c['id']}` — **{c['title']}**: {c['summary']}")

        lines.extend(["", "## Practical Diagnostics & Capture Guides", ""])
        for d in diagnostics:
            lines.append(f"- `{d['id']}` — **{d['title']}**: {d['summary']}")

        lines.append("")
        return "\n".join(lines)


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build freemocap-mcp SQLite knowledge index.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--corpus", type=Path, help="Path to an exported mcp-corpus.json file.")
    group.add_argument("--docs-repo", type=Path, help="Path to freemocap.github.io checkout.")
    parser.add_argument(
        "--local-workspace",
        type=Path,
        default=None,
        help="Optional polyrepo repos/ path for reading sibling sub-repo docs without network.",
    )
    parser.add_argument(
        "--soul-dir",
        type=Path,
        default=DEFAULT_SOUL_DIR,
        help=f"Optional Soul Markdown graph directory (default: {DEFAULT_SOUL_DIR}).",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=None,
        help=f"Optional distilled claims *.jsonl directory (default: <soul-dir>/evidence or {DEFAULT_EVIDENCE_DIR}).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=BUNDLED_KNOWLEDGE_DB_PATH,
        help=f"Output SQLite database path (default: {BUNDLED_KNOWLEDGE_DB_PATH}).",
    )
    args = parser.parse_args(argv)

    soul_dir = args.soul_dir if args.soul_dir and args.soul_dir.is_dir() else None
    evidence_dir = args.evidence_dir if args.evidence_dir and args.evidence_dir.is_dir() else None
    if args.corpus is not None:
        corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
        stats = compile_corpus_to_sqlite(corpus, args.out, soul_dir=soul_dir, evidence_dir=evidence_dir)
    else:
        stats = build_from_docs_repo(
            args.docs_repo,
            args.out,
            local_workspace=args.local_workspace,
            soul_dir=soul_dir,
            evidence_dir=evidence_dir,
        )

    print(
        f"Compiled knowledge DB: {stats.repo_count} repos, {stats.node_count} nodes, "
        f"{stats.edge_count} edges, {stats.evidence_count} evidence claims -> {stats.db_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
