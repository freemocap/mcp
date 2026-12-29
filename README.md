# freemocap-mcp

Model Context Protocol (MCP) server and institutional knowledge interface for the [FreeMoCap](https://github.com/freemocap) ecosystem.

`freemocap-mcp` exposes FreeMoCap diagnostics, logs, recordings, federated documentation, and architectural/philosophical context to any MCP-compatible AI client over Streamable HTTP (mounted inside FreeMoCap's FastAPI server at `/mcp`) and, in later milestones, standalone `stdio` and hosted knowledge-only deployments.

## Architecture

`freemocap-mcp` is an independent Python package that **never** imports `freemocap`, `skellycam`, `skellytracker`, or `skellyforge`. Live server integration works through an injected `FreeMoCapRuntimeProvider` protocol so the package stays lightweight and reusable across local, standalone, and hosted modes.

See [PLAN.md](PLAN.md) for the milestone roadmap and verification status.

## Current MCP Surface (Milestones 1–3)

- **Tools (read-only):**
  - Runtime & diagnostics: `get_server_health`, `list_logs`, `read_logs`, `list_recordings`, `inspect_recording`
  - Federated docs & knowledge graph: `search_knowledge`, `get_node`, `get_repo_context`
- **Resources:**
  - `freemocap://logs/latest`
  - `freemocap://map`
  - `freemocap://node/{section}/{slug}` (and single-/three-segment variants)

## Quick Local Test

```powershell
uv sync
uv run pytest -v
uv run uvicorn freemocap_mcp.server:create_standalone_starlette_app --factory --host 127.0.0.1 --port 8765
```

Point any Streamable HTTP MCP client at `http://127.0.0.1:8765/mcp` (or `http://localhost:53117/mcp` when running FreeMoCap Core).

## Rebuilding the Federated Knowledge Index

```powershell
uv run python -m freemocap_mcp.knowledge --docs-repo ../sites/freemocap.github.io --local-workspace ..
```
