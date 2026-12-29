# FreeMoCap MCP — Agent Guidance

Follow the containing workspace's `AGENTS.md` for Git policy, code comments policy, and continuity/skills.

## Ownership and boundaries

- `freemocap-mcp` owns the MCP protocol surface (tools, resources, prompts), runtime provider protocol, local log/recording diagnostics adapters, and the compiled knowledge index/graph query layer.
- **Standalone package invariant:** `freemocap-mcp` must never import `freemocap`, `skellycam`, `skellytracker`, or `skellyforge` (including in tests or type-only imports). Live server integration happens strictly through `FreeMoCapRuntimeProvider` injected by Core.
- **Read-only by default:** All diagnostic, log, recording, and knowledge tools are strictly read-only. Never mutate recordings, logs, or server state from MCP tools without an explicit future design decision.
- **Localhost security:** Streamable HTTP endpoints validate `Host` and `Origin` headers to guard against browser DNS-rebinding and cross-site requests when mounted on a local FreeMoCap server.
- **Zero hand-copied docs:** Technical docs and repo metadata are ingested programmatically from `freemocap.github.io` (which federates sub-repos via `data/repos.yml`).

## Testing

- Run unit and Streamable HTTP integration tests with `uv run pytest`.
- Verify recording inspection against the reference recording `~/freemocap_data/recordings/freemocap_test_data` when present, plus deterministic synthetic fixtures in `tests/` so CI stays self-contained.
