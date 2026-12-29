# freemocap-mcp

Model Context Protocol (MCP) server, `/mcp/ui` human portal, and institutional knowledge interface for the [FreeMoCap](https://github.com/freemocap) ecosystem.

`freemocap-mcp` exposes FreeMoCap diagnostics, `skellylogs`, recordings/calibration inspection, federated documentation, and FreeMoCap's distilled institutional "Soul" knowledge graph to any MCP-compatible AI client over Streamable HTTP (mounted inside FreeMoCap's FastAPI server at `/mcp` and `/mcp/ui`) — and to humans directly through `/mcp/ui`.

## Architecture

- **Standalone package:** `freemocap-mcp` **never** imports `freemocap`, `skellycam`, `skellytracker`, or `skellyforge`. Live server integration happens strictly through an injected `FreeMoCapRuntimeProvider` protocol.
- **Federated docs + Soul graph:** `knowledge.db` compiles `freemocap.github.io` federated docs together with the human-navigable typed Markdown graph in [soul/](soul/README.md) (`philosophy`, `invariant`, `concept`, `diagnostic`, `source`), automatically percolating governing invariants and mission context through `governs` and `justified_by` edges.
- **Repeatable ingestion:** `python -m freemocap_mcp.ingest` incrementally pulls YouTube captions (`yt-dlp`), `freemocap.org` pages, FreeMoCap University modules, and `skellybot-analysis` Discord CSV exports into gitignored `.sources/`.

See [PLAN.md](PLAN.md) for the milestone roadmap and verification status.

## Current MCP Surface (Milestones 1–5)

- **Tools (read-only):** `get_server_health`, `list_logs`, `read_logs`, `list_recordings`, `inspect_recording`, `search_knowledge`, `get_node`, `get_repo_context`
- **Resources:** `freemocap://map`, `freemocap://invariants`, `freemocap://logs/latest`, `freemocap://node/{section}/{slug}`
- **Prompts:** `troubleshoot_session`, `evaluate_recording_quality`, `contributor_briefing`, `learn_freemocap`
- **Human Portal UI:** `GET /mcp/ui`

## Quick Local Test

```powershell
uv sync
uv run pytest -v
uv run uvicorn freemocap_mcp.server:create_standalone_starlette_app --factory --host 127.0.0.1 --port 8765
```

- MCP endpoint: `http://127.0.0.1:8765/mcp` (or `http://localhost:53117/mcp` inside running FreeMoCap Core)
- Human portal: `http://127.0.0.1:8765/mcp/ui` (or `http://localhost:53117/mcp/ui`)
