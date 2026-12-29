# FreeMoCap MCP — Build Plan & Status

This file tracks the approved milestone plan, current verification status, and how to test each milestone locally.

## Global Milestone Checklist

- [x] **1.** Scaffold `repos/mcp` (`freemocap-mcp`), register it in `repos.toml`, and implement the standalone FastAPI-mountable MCP server with `skellylogs` and `~/freemocap_data` recording/calibration inspection tools verified by unit tests. *(Stopping Point 1)*
- [x] **2.** Bake `freemocap-mcp` into `repos/freemocap` (`pyproject.toml` + `/mcp` mount in `app.py` with live runtime provider and localhost/Origin guards) and verify against a running FreeMoCap server. *(Stopping Point 2)*
- [x] **3.** Add a machine-readable MCP corpus export to `repos/sites/freemocap.github.io` and build the SQLite FTS5 + graph index and knowledge search/navigation tools in `freemocap-mcp`. *(Stopping Point 3)*
- [x] **4.** Build and mount the interactive human portal UI at `/mcp/ui` (talking live to `/mcp` over Streamable HTTP) with Overview/Connect, Knowledge & Graph Explorer, Diagnostics Workbench (Logs & Recordings), and Raw MCP Playground, styled in FreeMoCap's Skull palette and verified end-to-end. *(Stopping Point 4)*
- [ ] **5.** Define the typed Markdown "Soul" knowledge graph schema, seed core architectural invariants and philosophy, build the distillation pipeline for YouTube (`video-eater`) transcripts and Discord logs, and add graph-edge percolation and starter MCP prompts. *(Stopping Point 5)*
- [ ] **6.** Add standalone `stdio` CLI mode and a public knowledge-only deployment configuration for `freemocap.org/mcp` (including `/mcp/ui` and `llms.txt` alignment). *(Stopping Point 6)*

## Completed Milestone Checklists

### Milestone 1
- [x] **1.1.** Clone `https://github.com/freemocap/mcp` into `repos/mcp`, register it in `repos.toml`, and create the `freemocap-mcp` package skeleton (`pyproject.toml`, `README.md`, `AGENTS.md`, `PLAN.md`, `uv` environment with `mcp` SDK + `pytest` + `httpx`).
- [x] **1.2.** Define the `FreeMoCapRuntimeProvider` protocol and `create_mcp_asgi_app(...)` Streamable HTTP factory (with localhost/Origin safety middleware and lifespan helper) so `freemocap-mcp` mounts cleanly onto any FastAPI app without importing Core.
- [x] **1.3.** Implement `skellylogs` discovery and log-reading tools (`list_logs`, `read_logs`, `freemocap://logs/latest`) supporting `skellylogs` custom levels (`LOOP`, `TRACE`, `SUCCESS`, `API`) and bounded filtering.
- [x] **1.4.** Implement `~/freemocap_data` recording and calibration inspection tools (`list_recordings`, `inspect_recording`) aligned with FreeMoCap's recording contract and verify them against `freemocap_test_data`.
- [x] **1.5.** Implement `get_server_health` backed by `FreeMoCapRuntimeProvider` and write end-to-end Streamable HTTP tests mounting `freemocap-mcp` inside a test FastAPI app.
- [x] **1.6.** Run the full `freemocap-mcp` test suite and record Milestone 1 verification results and a local quick-test command in `repos/mcp/PLAN.md`.

### Milestone 2
- [x] **2.1.** Add `freemocap-mcp` to `repos/freemocap/pyproject.toml` (`dependencies`, `[tool.uv.sources]`, `[tool.freemocap.workspace.sources]`), switch outer `repos.toml`'s `mcp` entry to `source = "freemocap-mcp"`, and install `freemocap-mcp` editably into `repos/freemocap/.venv`.
- [x] **2.2.** Implement Core's thin read-only `CoreMCPRuntimeProvider` in `repos/freemocap/freemocap/api/mcp/runtime_provider.py` exposing live server health (PID, FreeMoCap version, port, active posthoc/sync tasks, camera count, active `skellylogs` file, and resolved `~/freemocap_data` paths).
- [x] **2.3.** Mount `freemocap-mcp` at `/mcp` inside `repos/freemocap/freemocap/app/app.py` (`create_fastapi_app` + `app_lifespan`), preserving all pre-existing uncommitted UI edits on `jon/fixes` and enforcing localhost/Origin guards.
- [x] **2.4.** Write and run FastAPI integration tests in `repos/freemocap/freemocap/tests/test_mcp_endpoint.py` verifying `/mcp` (`initialize`, `tools/list`, `get_server_health`, `list_logs`, `inspect_recording`, `freemocap://logs/latest`, Host/Origin rejection) and existing `/health` compatibility, and update `repos/mcp/PLAN.md`.

### Milestone 3
- [x] **3.1.** Implement zero-dependency `scripts/export-mcp-corpus.mjs` (and `"export:mcp"` npm script) in `repos/sites/freemocap.github.io` to export `data/repos.yml`, `docs/`, `concepts/`, `build-docs/`, and federated sub-repo docs (`external/` or `--local-workspace` / `stub-docs/`) into a deterministic JSON corpus.
- [x] **3.2.** Implement the SQLite FTS5 + directed graph schema, compiler, and query engine (`KnowledgeIndex`) in `repos/mcp/freemocap_mcp/knowledge.py`.
- [x] **3.3.** Implement `search_knowledge`, `get_node`, `get_repo_context`, `freemocap://map`, and `freemocap://node/{node_id}` in `repos/mcp/freemocap_mcp/knowledge_tools.py` and register them in `server.py`.
- [x] **3.4.** Run the real pipeline from `repos/sites/freemocap.github.io` (with local federated sub-repos) to compile `freemocap_mcp/data/knowledge.db` and wire package-data inclusion in `repos/mcp/pyproject.toml`.
- [x] **3.5.** Write and run unit and Streamable HTTP tests covering the corpus exporter, SQLite FTS5/graph queries, and live MCP knowledge tools across both `repos/mcp` and `repos/freemocap`, then update `repos/mcp/PLAN.md` and checkpoint.

### Milestone 4
- [x] **4.1.** Add `/mcp/ui` route registration in `server.py` (`mount_mcp_routes` + `create_standalone_starlette_app`), bypass `/mcp/ui` in Core's request-logging middleware, and log `MCP UI: {app_url}/mcp/ui` on FreeMoCap startup in `app.py`.
- [x] **4.2.** Build the offline-ready browser Streamable HTTP MCP client + UI shell (`freemocap_mcp/ui/index.html`, `app.js`, `styles.css` in FreeMoCap's Skull palette) handling `initialize`, session persistence, `tools/list`, `tools/call`, and `resources/read` over SSE/JSON.
- [x] **4.3.** Implement the four portal views: Overview & Connect Bar, Knowledge & Graph Explorer (search, polyrepo map, rendered Markdown node viewer with clickable graph neighbors), Diagnostics Workbench (`skellylogs` + recordings/calibration), and Raw MCP Playground.
- [x] **4.4.** Add `freemocap_mcp/ui/*` wheel packaging rules in `pyproject.toml` and add HTTP route + static-asset serving tests across `repos/mcp` and `repos/freemocap`.
- [x] **4.5.** Visually verify the rendered `/mcp/ui` page in a live browser against a running server, fix any visual/UX rough edges, run full tests/lint, and update `PLAN.md` and checkpoint.

## Verification Log

### Milestone 4 (2026-12-29) — Implemented, Mounted in Core, & Live-Browser Verified

- **Live visual verification (`http://127.0.0.1:8766/mcp/ui`):** Caught and fixed CSS `[hidden]` override on `.error-banner` (`[hidden] { display: none !important; }`) and widened `.reader-prose` table measure (`88ch` for tables, `72ch` for prose).
- **JS syntax:** `node --check repos/mcp/freemocap_mcp/ui/app.js` → passed.
- **Lint (`repos/mcp`):** `uv run --directory repos/mcp --no-sync ruff check freemocap_mcp tests` → `All checks passed!`
- **Unit + Streamable HTTP tests (`repos/mcp`):** `uv run --directory repos/mcp --no-sync pytest -v` → **11 passed in 0.98s**
- **FreeMoCap Core integration test (`repos/freemocap`):** `uv run --directory repos/freemocap --no-sync pytest freemocap/tests/test_mcp_endpoint.py -v` → **1 passed** (verifies `/mcp`, `/mcp/ui`, `/mcp/ui/assets/app.js`, `/health`, Host `421` / Origin `403`).

### Try It Live

- **Inside running FreeMoCap Core (`poe run freemocap`):**
  - MCP endpoint: `http://localhost:53117/mcp`
  - Human portal: `http://localhost:53117/mcp/ui`
- **Standalone (`repos/mcp`):**
  ```powershell
  uv run uvicorn freemocap_mcp.server:create_standalone_starlette_app --factory --host 127.0.0.1 --port 8765
  ```
  - MCP endpoint: `http://127.0.0.1:8765/mcp`
  - Human portal: `http://127.0.0.1:8765/mcp/ui`
