# FreeMoCap Soul Knowledge Graph (`soul/`)

This directory holds the **human-navigable, Git-tracked institutional memory** of FreeMoCap.
Every file is plain Markdown with lightweight YAML frontmatter that compiles alongside the federated `freemocap.github.io` documentation into `freemocap_mcp/data/knowledge.db`.

## Node Types

| Folder / Type | Purpose |
| --- | --- |
| `philosophy/` (`philosophy`) | Mission, FreeMoCap Foundation principles, sustainability policy, project history |
| `invariants/` (`invariant`) | Non-negotiable architectural and engineering guardrails for contributors and AI agents |
| `concepts/` (`concept`) | Movement neuroscience, learning curriculum, validation & scientific rigor |
| `diagnostics/` (`diagnostic`) | Recurring failure modes, calibration/log triage checklists, verified fixes |
| `sources/` (`source`) | Curated provenance cards with exact timestamps for flagship talks, lectures, and papers |

## Directed Graph Edges (Frontmatter)

- `governs`: targets (e.g. `repo/freemocap`, `build/architecture`) constrained by this invariant or philosophy
- `justified_by`: philosophical principles explaining *why* a rule exists
- `explains`: docs/concepts deepened by this node
- `troubleshoots`: components or concepts this diagnostic helps debug
- `derived_from`: `source/...` provenance cards backing this node

## Rebuilding `knowledge.db`

```powershell
uv run python -m freemocap_mcp.knowledge --docs-repo ../sites/freemocap.github.io --local-workspace .. --soul-dir soul
```
