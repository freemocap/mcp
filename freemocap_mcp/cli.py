"""Command-line interface for running FreeMoCap MCP over stdio or Streamable HTTP."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from freemocap_mcp import __version__
from freemocap_mcp.knowledge import KnowledgeIndex, resolve_default_knowledge_db
from freemocap_mcp.obsidian_export import DEFAULT_OBSIDIAN_VAULT_DIR, export_obsidian_vault
from freemocap_mcp.runtime import DefaultLocalRuntimeProvider
from freemocap_mcp.server import (
    DEFAULT_LOCAL_ALLOWED_HOSTS,
    DEFAULT_LOCAL_ALLOWED_ORIGINS,
    DEFAULT_PUBLIC_ALLOWED_HOSTS,
    DEFAULT_PUBLIC_ALLOWED_ORIGINS,
    create_mcp_server,
    create_public_knowledge_app,
    create_standalone_starlette_app,
    default_transport_security,
)

SUBCOMMANDS = ("stdio", "serve", "llms-txt", "obsidian-export", "info")


def _parse_csv(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    items = [part.strip() for part in raw.split(",") if part.strip()]
    return items or None


def _add_runtime_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--knowledge-only",
        action="store_true",
        help="Disable all local-disk tools (logs, recordings, health) and expose only institutional knowledge.",
    )
    parser.add_argument(
        "--knowledge-db",
        type=Path,
        default=None,
        help="Optional override path to compiled knowledge.db (defaults to bundled DB).",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Override FreeMoCap data root (defaults to $FREEMOCAP_BASE_FOLDER or ~/freemocap_data).",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=None,
        help="Override skellylogs directory for local diagnostics.",
    )
    parser.add_argument(
        "--recordings-dir",
        type=Path,
        default=None,
        help="Override FreeMoCap recordings directory for local diagnostics.",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the freemocap-mcp CLI."""
    parser = argparse.ArgumentParser(
        prog="freemocap-mcp",
        description=(
            "Run the FreeMoCap Model Context Protocol (MCP) server over stdio (default) "
            "or Streamable HTTP, export llms.txt / Obsidian vaults, or print client snippets."
        ),
    )
    parser.add_argument("--version", action="version", version=f"freemocap-mcp {__version__}")

    subparsers = parser.add_subparsers(dest="command")

    p_stdio = subparsers.add_parser(
        "stdio",
        help="Run the MCP server over stdio (default when no subcommand is given).",
    )
    _add_runtime_args(p_stdio)

    p_serve = subparsers.add_parser(
        "serve",
        help="Run the standalone Streamable HTTP server + /mcp/ui portal via uvicorn.",
    )
    _add_runtime_args(p_serve)
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    p_serve.add_argument("--port", type=int, default=8766, help="Bind port (default: 8766).")
    p_serve.add_argument(
        "--mcp-path",
        default="/mcp",
        help="Streamable HTTP endpoint path (default: /mcp).",
    )
    p_serve.add_argument(
        "--public-url",
        default="https://freemocap.org",
        help="Canonical public URL rendered into /llms.txt (default: https://freemocap.org).",
    )
    p_serve.add_argument(
        "--allowed-hosts",
        default=None,
        help="Comma-separated Host header allowlist (defaults to localhost or freemocap.org in --knowledge-only).",
    )
    p_serve.add_argument(
        "--allowed-origins",
        default=None,
        help="Comma-separated Origin header allowlist for DNS-rebinding protection.",
    )
    p_serve.add_argument(
        "--no-ui",
        action="store_true",
        help="Disable the human portal at /mcp/ui.",
    )
    p_serve.add_argument(
        "--stateless",
        action="store_true",
        help="Run Streamable HTTP in stateless mode (always enabled in --knowledge-only).",
    )
    p_serve.add_argument(
        "--json-response",
        action="store_true",
        help="Return application/json instead of SSE streams where supported.",
    )
    p_serve.add_argument(
        "--log-level",
        default="info",
        choices=("critical", "error", "warning", "info", "debug", "trace"),
        help="Uvicorn log level (default: info).",
    )

    p_llms = subparsers.add_parser(
        "llms-txt",
        help="Render llms.txt from knowledge.db to stdout or a file.",
    )
    p_llms.add_argument(
        "--base-url",
        default="https://freemocap.org",
        help="Public site base URL (default: https://freemocap.org).",
    )
    p_llms.add_argument(
        "--knowledge-db",
        type=Path,
        default=None,
        help="Optional override path to compiled knowledge.db.",
    )
    p_llms.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write llms.txt to this path instead of stdout.",
    )

    p_obs = subparsers.add_parser(
        "obsidian-export",
        help="Export knowledge.db into a ready-to-open Obsidian vault.",
    )
    p_obs.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OBSIDIAN_VAULT_DIR,
        help=f"Output vault directory (default: {DEFAULT_OBSIDIAN_VAULT_DIR}).",
    )
    p_obs.add_argument(
        "--knowledge-db",
        type=Path,
        default=None,
        help="Optional override path to compiled knowledge.db.",
    )
    p_obs.add_argument("--no-stubs", action="store_true", help="Exclude documentation stubs.")
    p_obs.add_argument("--no-evidence", action="store_true", help="Exclude YouTube evidence notes.")

    p_info = subparsers.add_parser(
        "info",
        help="Show knowledge index stats and pasteable MCP client config snippets.",
    )
    p_info.add_argument(
        "--knowledge-db",
        type=Path,
        default=None,
        help="Optional override path to compiled knowledge.db.",
    )
    p_info.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")

    return parser


def _normalize_argv(argv: Sequence[str]) -> list[str]:
    """Allow bare `freemocap-mcp [stdio flags...]` without typing the `stdio` subcommand."""
    args = list(argv)
    if not args:
        return ["stdio"]
    first = args[0]
    if first in SUBCOMMANDS or first in ("-h", "--help", "--version"):
        return args
    if first.startswith("-"):
        return ["stdio", *args]
    return args


def _build_provider(args: argparse.Namespace) -> DefaultLocalRuntimeProvider:
    return DefaultLocalRuntimeProvider(
        data_dir=args.data_dir,
        log_dir=args.log_dir,
        recordings_dir=args.recordings_dir,
    )


def _run_stdio(args: argparse.Namespace) -> int:
    provider = _build_provider(args)
    mcp = create_mcp_server(
        provider,
        knowledge_db=args.knowledge_db,
        knowledge_only=bool(args.knowledge_only),
    )
    mcp.run(transport="stdio")
    return 0


def _run_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError:
        print(
            "uvicorn is required for `freemocap-mcp serve` (install `uvicorn` in this environment).",
            file=sys.stderr,
        )
        return 2

    hosts = _parse_csv(args.allowed_hosts)
    origins = _parse_csv(args.allowed_origins)

    if args.knowledge_only:
        app = create_public_knowledge_app(
            knowledge_db=args.knowledge_db,
            streamable_http_path=args.mcp_path,
            public_base_url=args.public_url,
            allowed_hosts=hosts or DEFAULT_PUBLIC_ALLOWED_HOSTS,
            allowed_origins=origins or DEFAULT_PUBLIC_ALLOWED_ORIGINS,
            include_ui=not args.no_ui,
            json_response=True,
        )
    else:
        security = default_transport_security(
            allowed_hosts=hosts or DEFAULT_LOCAL_ALLOWED_HOSTS,
            allowed_origins=origins or DEFAULT_LOCAL_ALLOWED_ORIGINS,
        )
        app = create_standalone_starlette_app(
            _build_provider(args),
            knowledge_db=args.knowledge_db,
            knowledge_only=False,
            streamable_http_path=args.mcp_path,
            include_ui=not args.no_ui,
            public_base_url=args.public_url,
            stateless_http=bool(args.stateless),
            json_response=bool(args.json_response),
            transport_security=security,
        )

    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level)
    return 0


def _run_llms_txt(args: argparse.Namespace) -> int:
    index = KnowledgeIndex(args.knowledge_db)
    content = index.format_llms_txt(public_base_url=args.base_url)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(content, encoding="utf-8")
        print(f"Wrote {args.out} ({len(content)} bytes)")
    else:
        sys.stdout.write(content)
    return 0


def _run_obsidian_export(args: argparse.Namespace) -> int:
    stats = export_obsidian_vault(
        db_path=args.knowledge_db,
        out_dir=args.out,
        include_stubs=not args.no_stubs,
        include_evidence=not args.no_evidence,
    )
    print(
        f"Exported Obsidian vault to {stats.vault_dir} "
        f"({stats.total_notes} notes, {stats.edge_links} edge links)"
    )
    return 0


def _client_config_snippets() -> dict[str, Any]:
    repo_dir = Path(__file__).resolve().parents[1]
    return {
        "stdio_uv_local_checkout": {
            "mcpServers": {
                "freemocap": {
                    "command": "uv",
                    "args": [
                        "run",
                        "--directory",
                        str(repo_dir),
                        "--no-sync",
                        "freemocap-mcp",
                        "stdio",
                    ],
                }
            }
        },
        "stdio_installed_binary": {
            "mcpServers": {
                "freemocap": {
                    "command": "freemocap-mcp",
                    "args": ["stdio"],
                }
            }
        },
        "streamable_http_local": {
            "mcpServers": {
                "freemocap": {
                    "url": "http://127.0.0.1:8766/mcp",
                }
            }
        },
        "streamable_http_public": {
            "mcpServers": {
                "freemocap": {
                    "url": "https://freemocap.org/mcp",
                }
            }
        },
    }


def _run_info(args: argparse.Namespace) -> int:
    index = KnowledgeIndex(args.knowledge_db)
    resolved_db = args.knowledge_db if args.knowledge_db is not None else resolve_default_knowledge_db()
    stats = index.stats()
    payload = {
        "version": __version__,
        "knowledge_db": str(resolved_db) if resolved_db is not None else None,
        "stats": stats,
        "client_configs": _client_config_snippets(),
    }
    if args.as_json:
        print(json.dumps(payload, indent=2))
        return 0

    print(f"FreeMoCap MCP v{__version__}")
    print(f"Knowledge DB: {payload['knowledge_db']}")
    if stats.get("available"):
        print(
            f"Index: {stats['node_count']} nodes, {stats['edge_count']} edges, "
            f"{stats.get('evidence_count', 0)} evidence claims"
        )
    else:
        print("Index: unavailable")
    print("\nAntigravity / Cursor / Claude Desktop (stdio via local uv checkout):")
    print(json.dumps(payload["client_configs"]["stdio_uv_local_checkout"], indent=2))
    print("\nStreamable HTTP (local preview / attached Core):")
    print(json.dumps(payload["client_configs"]["streamable_http_local"], indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the `freemocap-mcp` console script."""
    parser = build_parser()
    raw_argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(_normalize_argv(raw_argv))

    if args.command == "stdio":
        return _run_stdio(args)
    if args.command == "serve":
        return _run_serve(args)
    if args.command == "llms-txt":
        return _run_llms_txt(args)
    if args.command == "obsidian-export":
        return _run_obsidian_export(args)
    if args.command == "info":
        return _run_info(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
