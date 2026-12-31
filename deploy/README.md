# Deploying the Public Knowledge Server (`freemocap.org/mcp`)

This directory contains the deployment configuration for hosting `freemocap-mcp` publicly as a **knowledge-only, stateless, read-only** service behind `https://freemocap.org`.

## Security Boundary (`--knowledge-only`)

Public mode uses `create_public_knowledge_app()` (or `freemocap-mcp serve --knowledge-only`), which enforces:

1. **Zero local-machine surface:** `get_server_health`, `list_logs`, `read_logs`, `list_recordings`, `inspect_recording`, `freemocap://logs/latest`, `diagnose_session`, and `audit_calibration` are **never registered**.
2. **Knowledge-only surface:** Exposes strictly:
   - Tools: `search_knowledge`, `search_evidence`, `get_node`, `get_repo_context`
   - Resources: `freemocap://map`, `freemocap://invariants`, `freemocap://graph.json`, and `freemocap://node/{...}` templates
   - Prompts: `contributor_briefing`, `learn_freemocap`
   - HTTP routes: `/mcp` (stateless Streamable HTTP), `/mcp/ui` (human portal + Graph Explorer, automatically hiding local Diagnostics tabs), `/llms.txt`, `/healthz`, and `/` (307 → `/mcp/ui`)
3. **Host & Origin allowlisting:** DNS-rebinding protection remains active using `DEFAULT_PUBLIC_ALLOWED_HOSTS` (`freemocap.org`, `www.freemocap.org`, `mcp.freemocap.org`, `docs.freemocap.org`, `localhost`) and can be overridden via environment variables.
4. **Unprivileged container:** Runs as non-root `mcpuser` with only the bundled read-only SQLite `knowledge.db` and static UI assets.

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | Listening port inside the container |
| `FREEMOCAP_MCP_PUBLIC_URL` | `https://freemocap.org` | Canonical base URL rendered in `/llms.txt` |
| `FREEMOCAP_MCP_ALLOWED_HOSTS` | `DEFAULT_PUBLIC_ALLOWED_HOSTS` | Comma-separated `Host` allowlist (e.g. `freemocap.org,mcp.freemocap.org,*.run.app`) |
| `FREEMOCAP_MCP_ALLOWED_ORIGINS` | `DEFAULT_PUBLIC_ALLOWED_ORIGINS` | Comma-separated `Origin` allowlist for browser clients |

## Option A — Docker (Local Test or Self-Hosted VPS)

Build and run from `repos/mcp/`:

```bash
docker build -f deploy/Dockerfile -t freemocap-mcp:public .
docker run --rm -p 8080:8080 freemocap-mcp:public
```

Verify locally:

```bash
curl -s http://127.0.0.1:8080/healthz
curl -s http://127.0.0.1:8080/llms.txt | head -n 30
```

Then mount behind Nginx using [nginx-freemocap-org.conf](nginx-freemocap-org.conf).

## Option B — Stateless Container Platform (Cloud Run / Fly.io)

Because public mode runs with `stateless_http=True`, it scales horizontally to zero or many instances without sticky sessions:

```bash
# Example Cloud Run deployment (run after owner authorization for gCloud mutations)
gcloud run deploy freemocap-mcp \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars FREEMOCAP_MCP_PUBLIC_URL=https://freemocap.org,FREEMOCAP_MCP_ALLOWED_HOSTS=freemocap.org,mcp.freemocap.org,*.a.run.app
```

Map `mcp.freemocap.org` or proxy `https://freemocap.org/mcp` and `https://freemocap.org/mcp/ui` to the service URL.

## Keeping Static `freemocap.org/llms.txt` in Sync

If `freemocap.org` serves `/llms.txt` from static `httpdocs/` rather than proxying to the container, regenerate it directly from the same compiled `knowledge.db`:

```bash
uv run --directory repos/mcp --no-sync freemocap-mcp llms-txt \
  --base-url https://freemocap.org \
  --out repos/sites/freemocap_dot_org/httpdocs/llms.txt
```
