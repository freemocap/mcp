# freemocap-mcp

Model Context Protocol (MCP) server, `/mcp/ui` human portal (with interactive force-directed Graph Explorer), Obsidian vault exporter, and institutional knowledge interface for the [FreeMoCap](https://github.com/freemocap) ecosystem.

`freemocap-mcp` exposes local FreeMoCap diagnostics (`skellylogs`, `~/freemocap_data` recordings & calibration health), federated documentation from `freemocap.github.io`, and FreeMoCap's distilled institutional "Soul" knowledge graph to any MCP-compatible AI client over **`stdio`** or **Streamable HTTP** — and to humans directly through `/mcp/ui` or an exported Obsidian vault.

## Architecture

- **Standalone package:** `freemocap-mcp` **never** imports `freemocap`, `skellycam`, `skellytracker`, or `skellyforge`. Live Core server integration happens strictly through an injected `FreeMoCapRuntimeProvider` protocol.
- **Federated docs + Soul graph + Evidence ledger:** `freemocap_mcp/data/knowledge.db` compiles federated documentation together with the Obsidian-native typed Markdown graph in [soul/](soul/README.md) (`philosophy`, `invariant`, `concept`, `diagnostic`, `source`) and timestamped primary evidence claims (`soul/evidence/`), automatically percolating governing invariants and mission context through `governs` and `justified_by` edges.
- **Three deployment modes from one codebase:**
  1. **Attached to FreeMoCap Core:** Mounted at `/mcp` and `/mcp/ui` inside `freemocap`'s FastAPI server (`http://localhost:53117/mcp`).
  2. **Standalone local (`stdio` or Streamable HTTP):** Launched automatically by Antigravity / Cursor / Claude Desktop over `stdio`, or run locally with `freemocap-mcp serve`.
  3. **Public knowledge-only (`freemocap.org/mcp`):** `create_public_knowledge_app()` / `freemocap-mcp serve --knowledge-only` exposes zero local-disk tools while serving `/mcp`, `/mcp/ui`, `/llms.txt`, and `/healthz` (see [deploy/README.md](deploy/README.md)).

See [PLAN.md](PLAN.md) for the milestone roadmap and full verification log.

## MCP Surface

| Surface | Local / Attached Mode | Public `--knowledge-only` Mode |
| --- | --- | --- |
| **Tools** | `get_server_health`, `list_logs`, `read_logs`, `list_recordings`, `inspect_recording`, `search_knowledge`, `search_evidence`, `get_node`, `get_repo_context` (9) | `search_knowledge`, `search_evidence`, `get_node`, `get_repo_context` (4) |
| **Resources** | `freemocap://map`, `freemocap://invariants`, `freemocap://graph.json`, `freemocap://logs/latest`, `freemocap://node/{...}` | `freemocap://map`, `freemocap://invariants`, `freemocap://graph.json`, `freemocap://node/{...}` |
| **Prompts** | `troubleshoot_session`, `evaluate_recording_quality`, `contributor_briefing`, `learn_freemocap` (4) | `contributor_briefing`, `learn_freemocap` (2) |
| **HTTP Routes** | `/mcp`, `/mcp/ui`, `/llms.txt`, `/healthz`, `/` → `/mcp/ui` | `/mcp` (stateless), `/mcp/ui` (knowledge-only), `/llms.txt`, `/healthz`, `/` → `/mcp/ui` |

## Connect an AI Client (Antigravity, Cursor, Claude Desktop, VS Code)

### Option 1 — Zero-terminal `stdio` (recommended for local dev)

Paste into your MCP client config (in Antigravity: **`...` → MCP Servers → Manage MCP Servers → View raw config**, stored at `~/.gemini/config/mcp_config.json`):

```json
{
  "mcpServers": {
    "freemocap": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\Users\\jonma\\code-stuff\\github\\freemocap\\project\\repos\\mcp",
        "--no-sync",
        "freemocap-mcp",
        "stdio"
      ]
    }
  }
}
```

Or if `freemocap-mcp` is installed on your `PATH`:

```json
{
  "mcpServers": {
    "freemocap": {
      "command": "freemocap-mcp",
      "args": ["stdio"]
    }
  }
}
```

### Option 2 — Local Streamable HTTP + Human Portal (`/mcp/ui`)

```powershell
uv run --directory repos/mcp --no-sync freemocap-mcp serve --host 127.0.0.1 --port 8766
```

- Human portal & interactive Graph Explorer: `http://127.0.0.1:8766/mcp/ui`
- Streamable HTTP MCP URL: `http://127.0.0.1:8766/mcp` (or `http://localhost:53117/mcp` when FreeMoCap Core is running)
- `llms.txt`: `http://127.0.0.1:8766/llms.txt`

```json
{
  "mcpServers": {
    "freemocap": {
      "url": "http://127.0.0.1:8766/mcp"
    }
  }
}
```

## CLI Reference

```powershell
freemocap-mcp                         # Run over stdio (default)
freemocap-mcp stdio --knowledge-only  # Run over stdio with local-disk tools disabled
freemocap-mcp serve --port 8766       # Run standalone Streamable HTTP + /mcp/ui + /llms.txt
freemocap-mcp serve --knowledge-only  # Run stateless public knowledge-only server
freemocap-mcp llms-txt --out llms.txt # Export llms.txt directly from knowledge.db
freemocap-mcp obsidian-export         # Export knowledge.db to .obsidian-vault/ (279 notes + graph colors)
freemocap-mcp info                    # Print DB stats and pasteable client config snippets
```

## Development & Tests

```powershell
uv sync
uv run ruff check freemocap_mcp tests
uv run pytest -v
```
