# FreeMoCap MCP — Build Plan & Status

This file tracks the approved milestone plan, current verification status, and how to test each milestone locally.

## Global Milestone Checklist

- [x] **1.** Scaffold `repos/mcp` (`freemocap-mcp`), register it in `repos.toml`, and implement the standalone FastAPI-mountable MCP server with `skellylogs` and `~/freemocap_data` recording/calibration inspection tools verified by unit tests. *(Stopping Point 1)*
- [x] **2.** Bake `freemocap-mcp` into `repos/freemocap` (`pyproject.toml` + `/mcp` mount in `app.py` with live runtime provider and localhost/Origin guards) and verify against a running FreeMoCap server. *(Stopping Point 2)*
- [x] **3.** Add a machine-readable MCP corpus export to `repos/sites/freemocap.github.io` and build the SQLite FTS5 + graph index and knowledge search/navigation tools in `freemocap-mcp`. *(Stopping Point 3)*
- [x] **4.** Build and mount the interactive human portal UI at `/mcp/ui` (talking live to `/mcp` over Streamable HTTP) with Overview/Connect, Knowledge & Graph Explorer, Diagnostics Workbench (Logs & Recordings), and Raw MCP Playground, styled in FreeMoCap's Skull palette and verified end-to-end. *(Stopping Point 4)*
- [x] **5.** Define the typed Markdown "Soul" knowledge graph schema, seed core architectural invariants and philosophy, build the distillation pipeline for YouTube (`video-eater`) transcripts and Discord logs, and add graph-edge percolation and starter MCP prompts. *(Stopping Point 5)*
- [ ] **6.** Add standalone `stdio` CLI mode and a public knowledge-only deployment configuration for `freemocap.org/mcp` (including `/mcp/ui` and `llms.txt` alignment). *(Stopping Point 6)*

## Completed Milestone Checklists

### Milestone 5 (Soul Knowledge Graph, Repeatable Ingestion, Percolation & Prompts)
- [x] **5.1.** Survey `C:\Users\jonma\code-stuff\github\freemocap\org\freemocap_foundation` (read-only) and build the repeatable, incremental ingestion package `freemocap_mcp/ingest/` (YouTube `yt-dlp` caption/metadata puller with VTT deduplication, `freemocap.org` HTML extractor, `university` curriculum DAG extractor, and `skellybot-analysis` Discord CSV loader) storing raw caches under gitignored `repos/mcp/.sources/`.
- [x] **5.2.** Run the full incremental YouTube transcript pull across `@jonmatthis`, `@skelly-freemocap`, and the 3 flagship podcasts, plus extract `freemocap.org` and `university` into `repos/mcp/.sources/`, and report exact coverage & disk size.
- [x] **5.3.** Define the typed Markdown "Soul" knowledge graph schema (`philosophy`, `invariant`, `concept`, `diagnostic`, `source` with `governs`, `justified_by`, `explains`, `troubleshoots`, `derived_from` edges) and extend `freemocap_mcp/knowledge.py` so `knowledge.db` compiles federated docs + `repos/mcp/soul/` together.
- [x] **5.4.** Distill and author the initial canonical `repos/mcp/soul/` graph grounded in the ingested sources: FreeMoCap mission/Foundation vibe-check (explicitly flagging unfunded grants as values-only, never active plans), Jon Matthis & project history, core engineering invariants for contributor AIs, movement-science concepts (bridging `university` + HMN lectures + Aaron's validation dissertation), starter diagnostics, and curated flagship video source cards with timestamps.
- [x] **5.5.** Wire automatic graph-edge percolation (`governs` / `justified_by`) into `search_knowledge`, `get_node`, and `get_repo_context` + add `freemocap://invariants` resource and the 4 starter MCP prompts (`troubleshoot_session`, `evaluate_recording_quality`, `contributor_briefing`, `learn_freemocap`), and surface Prompts in `/mcp/ui`.
- [x] **5.6.** Compile the unified federated-docs + Soul `knowledge.db`, run full unit/e2e/Core tests and lint, and update `repos/mcp/PLAN.md` and continuity checkpoint for Stopping Point 5.

## Verification Log

### Milestone 5 (2026-12-29) — Implemented, Compiled, & Verified Locally (Not Yet Committed/Pushed)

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
```
