# FreeMoCap MCP — Build Plan & Status

This file tracks the approved milestone plan, current verification status, and how to test each milestone locally.

## Global Milestone Checklist

- [x] **1.** Scaffold `repos/mcp` (`freemocap-mcp`), register it in `repos.toml`, and implement the standalone FastAPI-mountable MCP server with `skellylogs` and `~/freemocap_data` recording/calibration inspection tools verified by unit tests. *(Stopping Point 1)*
- [x] **2.** Bake `freemocap-mcp` into `repos/freemocap` (`pyproject.toml` + `/mcp` mount in `app.py` with live runtime provider and localhost/Origin guards) and verify against a running FreeMoCap server. *(Stopping Point 2)*
- [x] **3.** Add a machine-readable MCP corpus export to `repos/sites/freemocap.github.io` and build the SQLite FTS5 + graph index and knowledge search/navigation tools in `freemocap-mcp`. *(Stopping Point 3)*
- [x] **4.** Build and mount the interactive human portal UI at `/mcp/ui` (talking live to `/mcp` over Streamable HTTP) with Overview/Connect, Knowledge & Graph Explorer, Diagnostics Workbench (Logs & Recordings), and Raw MCP Playground, styled in FreeMoCap's Skull palette and verified end-to-end. *(Stopping Point 4)*
- [x] **5.** Define the typed Markdown "Soul" knowledge graph schema, seed core architectural invariants and philosophy, build the distillation pipeline for YouTube (`video-eater`) transcripts and Discord logs, and add graph-edge percolation and starter MCP prompts. *(Stopping Point 5)*
- [x] **6.** Add standalone `stdio` CLI mode and a public knowledge-only deployment configuration for `freemocap.org/mcp` (including `/mcp/ui` and `llms.txt` alignment). *(Stopping Point 6)*

## Completed Milestone Checklists

### Milestone 6 (Standalone `stdio` CLI & Public `freemocap.org/mcp` Deployment)
- [x] **6.1.** Add strict `knowledge_only` mode to `server.py` / `prompts.py`, implement `KnowledgeIndex.format_llms_txt(...)` and `create_public_knowledge_app(...)` (exposing `/mcp`, `/mcp/ui`, `/llms.txt`, `/healthz` with zero local-disk tools), and make `/mcp/ui` gracefully adapt when local diagnostics tools are absent.
- [x] **6.2.** Implement the `freemocap-mcp` CLI (`freemocap_mcp/cli.py`, `__main__.py`, and `[project.scripts]` in `pyproject.toml`) supporting `stdio` (default for zero-terminal Antigravity/Claude/Cursor launch), `serve`, `llms-txt`, `obsidian-export`, and `info`.
- [x] **6.3.** Add production deployment artifacts under `repos/mcp/deploy/` (`Dockerfile`, `nginx-freemocap-org.conf`, and `deploy/README.md`) for hosting `freemocap.org/mcp`, `/mcp/ui`, and `/llms.txt`.
- [x] **6.4.** Add end-to-end tests (`tests/test_milestone6_cli_and_public.py`) covering `stdio` wiring, `knowledge_only` security isolation, `Host` validation, `/llms.txt`, `/healthz`, and CLI commands, and update `README.md` and `PLAN.md`.
- [x] **6.5.** Run full `ruff check`, `node --check`, and `pytest` suites across `repos/mcp` and `repos/freemocap`, commit & push Milestone 6 to `repos/mcp` (`main`), and restart the preview server.

### Milestone 5 (Soul Knowledge Graph, Repeatable Ingestion, Percolation & Prompts)
- [x] **5.1.** Survey `C:\Users\jonma\code-stuff\github\freemocap\org\freemocap_foundation` (read-only) and build the repeatable, incremental ingestion package `freemocap_mcp/ingest/` (YouTube `yt-dlp` caption/metadata puller with VTT deduplication, `freemocap.org` HTML extractor, `university` curriculum DAG extractor, and `skellybot-analysis` Discord CSV loader) storing raw caches under gitignored `repos/mcp/.sources/`.
- [x] **5.2.** Run the full incremental YouTube transcript pull across `@jonmatthis`, `@skelly-freemocap`, and the 3 flagship podcasts, plus extract `freemocap.org` and `university` into `repos/mcp/.sources/`, and report exact coverage & disk size.
- [x] **5.3.** Define the typed Markdown "Soul" knowledge graph schema (`philosophy`, `invariant`, `concept`, `diagnostic`, `source` with `governs`, `justified_by`, `explains`, `troubleshoots`, `derived_from` edges) and extend `freemocap_mcp/knowledge.py` so `knowledge.db` compiles federated docs + `repos/mcp/soul/` together.
- [x] **5.4.** Distill and author the initial canonical `repos/mcp/soul/` graph grounded in the ingested sources: FreeMoCap mission/Foundation vibe-check (explicitly flagging unfunded grants as values-only, never active plans), Jon Matthis & project history, core engineering invariants for contributor AIs, movement-science concepts (bridging `university` + HMN lectures + Aaron's validation dissertation), starter diagnostics, and curated flagship video source cards with timestamps.
- [x] **5.5.** Wire automatic graph-edge percolation (`governs` / `justified_by`) into `search_knowledge`, `get_node`, and `get_repo_context` + add `freemocap://invariants` resource and the 4 starter MCP prompts (`troubleshoot_session`, `evaluate_recording_quality`, `contributor_briefing`, `learn_freemocap`), and surface Prompts in `/mcp/ui`.
- [x] **5.6.** Compile the unified federated-docs + Soul `knowledge.db`, run full unit/e2e/Core tests and lint, and update `repos/mcp/PLAN.md` and continuity checkpoint for Stopping Point 5.

## Verification Log

### Milestone 6 — Standalone `stdio` CLI & Public `freemocap.org/mcp` Deployment (2026-12-30)

- **Strict `knowledge_only` mode & public app (`create_public_knowledge_app`):** Disables all 5 local-disk diagnostic tools, `freemocap://logs/latest`, and local diagnostic prompts while serving stateless Streamable HTTP at `/mcp`, adaptive human portal + Force-Directed Graph Explorer at `/mcp/ui`, dynamic `/llms.txt` generated directly from `knowledge.db`, `/healthz`, and `/` → `/mcp/ui` with DNS-rebinding `Host`/`Origin` allowlists and `Mcp-Session-Id` CORS exposure.
- **`freemocap-mcp` CLI (`freemocap_mcp/cli.py`, `__main__.py`, `[project.scripts]`):** Supports `stdio` (default for zero-terminal Antigravity / Cursor / Claude Desktop launch), `serve`, `llms-txt`, `obsidian-export`, and `info`.
- **Public hosting artifacts (`deploy/`):** Added non-root `Dockerfile` (with `/healthz` healthcheck), `nginx-freemocap-org.conf` reverse-proxy snippet, and `deploy/README.md` runbook for Docker, Cloud Run / Fly.io, and static `freemocap.org/llms.txt` sync.
- **Verification:** `ruff check freemocap_mcp tests` clean; `node --check freemocap_mcp/ui/app.js` clean; `repos/mcp` `pytest -v` → **24 passed in 2.75s**; `repos/freemocap` `pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed**.

### Phase 5D — Obsidian Vault Exporter & Interactive Force-Directed Graph (2026-12-30) — Committed & Pushed

- **Obsidian-native `soul/` authoring vault:** `soul_graph.py` resolves `[[wikilinks]]` and preserves `tags:` across all 30 canonical `soul/` Markdown files.
- **Full-graph Obsidian vault exporter (`freemocap_mcp.obsidian_export`):** Exports `knowledge.db` into gitignored `.obsidian-vault/` (**279 notes**: 202 knowledge/Soul/repo/doc nodes + 18 Evidence Theme hubs + 58 YouTube video cards + `00-Home.md`, **687 directed wikilinks**, and pre-colored FreeMoCap Skull `.obsidian/graph.json`).
- **Browser Force-Directed Graph (`/mcp/ui` → Graph tab):** Exposed `freemocap://graph.json` MCP resource and built a zero-dependency HTML5 Canvas force-directed graph explorer with drag/pan/zoom, hover neighborhood spotlight, type & Soul-only/Stub filters, search highlight, and click-to-inspect drawer.
- **Verification:** `ruff check` clean; `node --check freemocap_mcp/ui/app.js` clean; `repos/mcp` `pytest -v` → **18 passed in 1.29s**; `repos/freemocap` `pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed**.

### Phase 5C — Complete Strata A–E Distillation (2026-12-30) — Committed & Pushed (`repos/mcp@719c54e`)

- **Full 5-Stratum Evidence Ledger (`soul/evidence/stratum_{a..e}_claims.jsonl`):** **245 verified, timestamped, canonicalized atomic claims** across all 5 strata (A: 63, B: 48, C: 60, D: 40, E: 34) with bi-temporal `era` and `epistemic_status` (`active`, `historical`, `superseded`, `vibe-check-only`) and clickable YouTube `&t=<sec>s` links.
- **Canonical Soul Graph (`repos/mcp/soul/`, 30 Markdown nodes):**
  - **Stratum B (v2 Engineering):** `invariant/skellycam-capture-and-sync`, `invariant/truth-preserving-pipeline-and-ui`, `source/2025-2026-v2-engineering-livestreams`.
  - **Stratum C (Science & Validation):** enriched `concept/validation-and-scientific-rigor` (Aaron Cherian's Qualisys `<30 mm` / `2–5°` dissertation benchmarks & RTMPose/MediaPipe/ViTPose tradeoffs), enriched `concept/natural-movement-neuroscience` (HMN24/25, 1.5–2.0 s lookahead, optic-flow curl, neuromotor hierarchy, state spaces, anti-filtration pedagogy), added `source/2024-2025-validation-and-hmn-lectures`.
  - **Stratum D (Workflows & AI Pedagogy):** `diagnostic/capture-setup-and-kinematics-guide`, `philosophy/autological-ai-and-knowledge-trees`, `source/2022-2025-setup-qa-kinematics-and-skellybot`.
  - **Stratum E (Historical v0/v1 Archaeology):** `philosophy/v0-v1-lessons-and-engineering-culture`, `source/2022-2024-v0-v1-archaeology` (`status: historical` with `supersedes` links).
- **Portal UI (`/mcp/ui`):** Added Stratum A–E filter dropdown and badges to the **Evidence** explorer.
- **Unified compiled index (`freemocap_mcp/data/knowledge.db`, 2.52 MB):** **9 repos, 202 nodes** (172 federated docs + 30 canonical Soul nodes), **687 directed edges, 245 indexed evidence claims**.
- **Verification:** `ruff check` clean; `node --check freemocap_mcp/ui/app.js` clean; `repos/mcp` `pytest -v` → **17 passed in 4.28s**; `repos/freemocap` `pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed**.

### Phase 5B — Whisper Pass, Stratum A Pilot & `search_evidence` (2026-12-29) — Committed & Pushed (`repos/mcp@3252af1`)

- **RTX 3090 Whisper Pass (`freemocap_mcp.ingest.whisper_pass`):** Transcribed 5 spoken uncaptioned videos (`+48,066 words`, 6m 29s, `$0`, `large-v3-turbo` `float16`), including Aaron Cherian's validation dissertation (`qCC9H3csFxk`, `11,760 words`), Exploratory Kinematic Analysis (`-BW9weOyG4A`, `17,582 words`), and Alpha GUI Chat (`0k-jvAz8NDI`, `17,985 words`). Complete archive in `.sources/youtube/`: **149 transcripts, 1,408,239 words, 7.40 MB**.
- **Deterministic Stratification (`freemocap_mcp.distill stratify` + `soul/codebook.yml`):** Partitioned all 149 transcripts into Strata A (12 videos / 112k words), B (8 / 117k), C (25 / 296k), D (31 / 279k), and E (73 / 603k).
- **Stratum A Pilot Distillation & Soul Promotion:**
  - **63 canonicalized timestamped atomic claims** across all 12 Stratum A videos (2021–2026) written to `soul/evidence/stratum_a_claims.jsonl` (49 KB; 9 canonical themes; 50 `active`, 5 `historical`, 4 `superseded`, 4 `vibe-check-only`).
  - Added 4 new Soul nodes (`governance-and-sustainability`, `covert-education-and-ethical-access`, `commodity-hardware-and-v2-evolution`, `2021-2024-early-strategy-and-podcasts`) + enriched `2026-state-of-the-skelly`, with `supersedes` edges and `era` metadata in `soul_graph.py`.
- **`search_evidence` Tool & `/mcp/ui` Evidence Explorer:** Added `evidence` + `evidence_fts` FTS5 tables in `knowledge.py`, registered 9th MCP tool `search_evidence(query, stratum?, era?, epistemic_status?, category?, theme?, limit?)`, and added the **Evidence** explorer to `/mcp/ui`.
- **Unified compiled index (`freemocap_mcp/data/knowledge.db`, 2.10 MB):** **9 repos, 193 nodes** (172 federated docs + 21 canonical `soul/` nodes), **626 directed edges, 63 indexed evidence claims**.
- **Verification:** `ruff check` clean; `node --check freemocap_mcp/ui/app.js` clean; `repos/mcp` `pytest -v` → **17 passed in 1.07s**; `repos/freemocap` `pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed**.

### Milestone 5 (2026-12-29) — Committed & Pushed (`repos/mcp@15ca6e5`)

- **Incremental raw source cache (`repos/mcp/.sources/`, gitignored):**
  - **YouTube (`@jonmatthis` + `@skelly-freemocap` + 3 flagship podcasts):** 185 videos cataloged across 18 playlists; **144 deduplicated timestamped transcripts** pulled (**1,360,173 words**, **7.14 MB** raw on disk; 41 videos had no English captions).
  - **`freemocap.org`:** 7 HTML pages + 14 bibliography entries extracted.
  - **FreeMoCap University:** 55 curriculum modules extracted.
  - **Discord (`skellybot-analysis`):** privacy-preserving CSV thread loader (`freemocap_mcp.ingest.discord_csv`) tested and ready for live channel/forum exports.
- **Unified compiled index (`freemocap_mcp/data/knowledge.db`, 1.98 MB):**
  - **9 repos, 189 nodes** (172 federated docs + 17 canonical `soul/` nodes), **601 directed graph edges**.
- **Lint & JS:** `ruff check freemocap_mcp tests` → `All checks passed!`; `node --check freemocap_mcp/ui/app.js` → passed.
- **Tests:**
  - `repos/mcp`: `pytest -v` → **15 passed in 1.11s** (VTT deduplication, Discord CSV loader, Soul graph + `vibe-check-only` provenance, `governs`/`justified_by` percolation, `freemocap://invariants`, all 4 MCP Prompts over Streamable HTTP, live `freemocap_test_data`, and `/mcp/ui`).
  - `repos/freemocap`: `pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed**.

### Repeatable Ingestion & Rebuild Commands (2027+ Ready)

```powershell
cd repos/mcp

# Pull only newly published YouTube videos/livestreams (incremental by video_id):
uv run python -m freemocap_mcp.ingest youtube

# Refresh freemocap.org, University, or a skellybot-analysis Discord CSV scrape:
uv run python -m freemocap_mcp.ingest website --repo ../sites/freemocap_dot_org
uv run python -m freemocap_mcp.ingest university --repo C:\Users\jonma\code-stuff\github\freemocap\other\university
uv run python -m freemocap_mcp.ingest discord --scrape-dir <path-to-skellybot-scrape>

# Recompile federated docs + soul/ into knowledge.db:
uv run python -m freemocap_mcp.knowledge --docs-repo ../sites/freemocap.github.io --local-workspace .. --soul-dir soul

# Export the complete knowledge graph into a pre-colored Obsidian exploration vault (.obsidian-vault/):
uv run python -m freemocap_mcp.obsidian_export
```
