"""FastMCP server assembly, Streamable HTTP mounting, and localhost security defaults."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import StreamableHTTPASGIApp
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse
from starlette.routing import Route

from freemocap_mcp import __version__
from freemocap_mcp.health import register_health_tools
from freemocap_mcp.knowledge import KnowledgeIndex
from freemocap_mcp.knowledge_tools import register_knowledge_tools
from freemocap_mcp.logs import register_log_tools
from freemocap_mcp.prompts import register_prompts
from freemocap_mcp.recordings import register_recording_tools
from freemocap_mcp.runtime import DefaultLocalRuntimeProvider, FreeMoCapRuntimeProvider
from freemocap_mcp.ui_routes import build_ui_routes

DEFAULT_SERVER_NAME = "FreeMoCap"
DEFAULT_SERVER_INSTRUCTIONS = (
    "Read-only diagnostics and institutional knowledge interface for FreeMoCap. "
    "Use the log, recording, and server health tools to inspect local sessions without mutating data."
)
KNOWLEDGE_ONLY_SERVER_INSTRUCTIONS = (
    "Public read-only institutional knowledge interface for FreeMoCap. "
    "Search federated documentation, canonical Soul invariants/philosophy, polyrepo contracts, "
    "and timestamped primary evidence quotes without local machine access."
)

DEFAULT_PUBLIC_ALLOWED_HOSTS: tuple[str, ...] = (
    "freemocap.org",
    "www.freemocap.org",
    "mcp.freemocap.org",
    "docs.freemocap.org",
    "127.0.0.1:*",
    "localhost:*",
    "127.0.0.1",
    "localhost",
)

DEFAULT_PUBLIC_ALLOWED_ORIGINS: tuple[str, ...] = (
    "https://freemocap.org",
    "https://www.freemocap.org",
    "https://mcp.freemocap.org",
    "https://docs.freemocap.org",
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://127.0.0.1",
    "http://localhost",
)

DEFAULT_LOCAL_ALLOWED_HOSTS: tuple[str, ...] = (
    "127.0.0.1:*",
    "localhost:*",
    "[::1]:*",
    "127.0.0.1",
    "localhost",
    "[::1]",
)

DEFAULT_LOCAL_ALLOWED_ORIGINS: tuple[str, ...] = (
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://[::1]:*",
    "https://127.0.0.1:*",
    "https://localhost:*",
    "https://[::1]:*",
    "http://127.0.0.1",
    "http://localhost",
    "http://[::1]",
    "https://127.0.0.1",
    "https://localhost",
    "https://[::1]",
)


def default_transport_security(
    *,
    allowed_hosts: list[str] | tuple[str, ...] | None = None,
    allowed_origins: list[str] | tuple[str, ...] | None = None,
    enable_dns_rebinding_protection: bool = True,
) -> TransportSecuritySettings:
    """Build localhost-safe Host/Origin validation settings for Streamable HTTP."""
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=enable_dns_rebinding_protection,
        allowed_hosts=list(DEFAULT_LOCAL_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts),
        allowed_origins=list(DEFAULT_LOCAL_ALLOWED_ORIGINS if allowed_origins is None else allowed_origins),
    )


@dataclass(frozen=True)
class MCPAppHandle:
    """Bundle returned by create_mcp_asgi_app for mounting into FastAPI/Starlette."""

    mcp: FastMCP
    asgi_app: Starlette
    endpoint: StreamableHTTPASGIApp
    provider: FreeMoCapRuntimeProvider
    streamable_http_path: str

    @asynccontextmanager
    async def lifespan(self) -> AsyncIterator[None]:
        """Run the Streamable HTTP session manager inside a host FastAPI lifespan.

        Starlette/FastAPI do not invoke a mounted sub-app's lifespan automatically, so
        host applications chain this context manager inside their own lifespan.
        """
        async with self.mcp.session_manager.run():
            yield


def create_mcp_server(
    provider: FreeMoCapRuntimeProvider | None = None,
    *,
    knowledge_db: Path | None = None,
    knowledge_only: bool = False,
    name: str = DEFAULT_SERVER_NAME,
    instructions: str | None = None,
    streamable_http_path: str = "/mcp",
    stateless_http: bool = False,
    json_response: bool = False,
    transport_security: TransportSecuritySettings | None = None,
    register_callbacks: tuple[Callable[[FastMCP, FreeMoCapRuntimeProvider], None], ...] = (),
) -> FastMCP:
    """Construct a configured FastMCP instance bound to a runtime provider (or knowledge-only)."""
    resolved_provider = provider if provider is not None else DefaultLocalRuntimeProvider()
    security = transport_security if transport_security is not None else default_transport_security()
    knowledge_index = KnowledgeIndex(knowledge_db)
    resolved_instructions = (
        instructions
        if instructions is not None
        else (KNOWLEDGE_ONLY_SERVER_INSTRUCTIONS if knowledge_only else DEFAULT_SERVER_INSTRUCTIONS)
    )

    mcp = FastMCP(
        name=name,
        instructions=resolved_instructions,
        streamable_http_path=streamable_http_path,
        stateless_http=stateless_http,
        json_response=json_response,
        transport_security=security,
    )

    if not knowledge_only:
        register_health_tools(mcp, resolved_provider)
        register_log_tools(mcp, resolved_provider)
        register_recording_tools(mcp, resolved_provider)
    register_knowledge_tools(mcp, knowledge_index)
    register_prompts(mcp, include_local_diagnostics=not knowledge_only)

    for register in register_callbacks:
        register(mcp, resolved_provider)

    return mcp


def create_mcp_asgi_app(
    provider: FreeMoCapRuntimeProvider | None = None,
    *,
    knowledge_db: Path | None = None,
    knowledge_only: bool = False,
    name: str = DEFAULT_SERVER_NAME,
    instructions: str | None = None,
    streamable_http_path: str = "/mcp",
    stateless_http: bool = False,
    json_response: bool = False,
    transport_security: TransportSecuritySettings | None = None,
    register_callbacks: tuple[Callable[[FastMCP, FreeMoCapRuntimeProvider], None], ...] = (),
) -> MCPAppHandle:
    """Create a FastMCP Streamable HTTP ASGI application and lifespan handle."""
    resolved_provider = provider if provider is not None else DefaultLocalRuntimeProvider()
    mcp = create_mcp_server(
        resolved_provider,
        knowledge_db=knowledge_db,
        knowledge_only=knowledge_only,
        name=name,
        instructions=instructions,
        streamable_http_path=streamable_http_path,
        stateless_http=stateless_http,
        json_response=json_response,
        transport_security=transport_security,
        register_callbacks=register_callbacks,
    )
    asgi_app = mcp.streamable_http_app()
    endpoint = StreamableHTTPASGIApp(mcp.session_manager)
    return MCPAppHandle(
        mcp=mcp,
        asgi_app=asgi_app,
        endpoint=endpoint,
        provider=resolved_provider,
        streamable_http_path=streamable_http_path,
    )


def mount_mcp_routes(
    app: Any,
    handle: MCPAppHandle,
    *,
    path: str | None = None,
    include_ui: bool = True,
) -> None:
    """Attach Streamable HTTP routes (and optional /ui portal) directly onto a FastAPI/Starlette app.

    Direct route registration avoids Starlette Mount's 307 trailing-slash redirect on
    POST /mcp, which breaks MCP clients that do not replay POST bodies across redirects.
    """
    base_path = (path if path is not None else handle.streamable_http_path).rstrip("/") or "/"
    candidate_paths = [base_path] if base_path == "/" else [base_path, f"{base_path}/"]
    for route_path in candidate_paths:
        app.router.routes.append(
            Route(
                route_path,
                endpoint=handle.endpoint,
                methods=["GET", "POST", "DELETE"],
                include_in_schema=False,
            )
        )
    if include_ui:
        app.router.routes.extend(build_ui_routes(mcp_base_path=base_path))


def _split_csv_env(env_var: str) -> list[str] | None:
    raw = os.environ.get(env_var, "").strip()
    if not raw:
        return None
    return [part.strip() for part in raw.split(",") if part.strip()]


def create_standalone_starlette_app(
    provider: FreeMoCapRuntimeProvider | None = None,
    *,
    knowledge_db: Path | None = None,
    knowledge_only: bool = False,
    streamable_http_path: str = "/mcp",
    include_ui: bool = True,
    public_base_url: str = "https://freemocap.org",
    stateless_http: bool = False,
    json_response: bool = False,
    transport_security: TransportSecuritySettings | None = None,
) -> Starlette:
    """Create a runnable standalone Starlette Streamable HTTP app (e.g. for uvicorn --factory)."""
    handle = create_mcp_asgi_app(
        provider,
        knowledge_db=knowledge_db,
        knowledge_only=knowledge_only,
        streamable_http_path=streamable_http_path,
        stateless_http=stateless_http,
        json_response=json_response,
        transport_security=transport_security,
    )
    index = KnowledgeIndex(knowledge_db)
    base_path = streamable_http_path.rstrip("/") or "/mcp"
    ui_path = f"{base_path}/ui"

    async def serve_llms_txt(_request: Request) -> PlainTextResponse:
        return PlainTextResponse(
            index.format_llms_txt(public_base_url=public_base_url),
            media_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    async def serve_healthz(_request: Request) -> JSONResponse:
        stats = index.stats()
        return JSONResponse(
            {
                "status": "ok",
                "mode": "knowledge-only" if knowledge_only else "standalone",
                "mcp_version": __version__,
                "knowledge_available": bool(stats.get("available")),
                "node_count": int(stats.get("node_count") or 0),
                "edge_count": int(stats.get("edge_count") or 0),
                "evidence_count": int(stats.get("evidence_count") or 0),
            }
        )

    async def redirect_root(_request: Request) -> RedirectResponse:
        return RedirectResponse(url=ui_path, status_code=307)

    extra_routes: list[Route] = [
        Route("/healthz", endpoint=serve_healthz, methods=["GET"], include_in_schema=False),
        Route("/llms.txt", endpoint=serve_llms_txt, methods=["GET"], include_in_schema=False),
    ]
    if include_ui:
        extra_routes.extend(build_ui_routes(mcp_base_path=base_path))
        extra_routes.append(Route("/", endpoint=redirect_root, methods=["GET"], include_in_schema=False))

    handle.asgi_app.router.routes.extend(extra_routes)
    return handle.asgi_app


def create_public_knowledge_app(
    *,
    knowledge_db: Path | None = None,
    streamable_http_path: str = "/mcp",
    public_base_url: str | None = None,
    allowed_hosts: list[str] | tuple[str, ...] | None = None,
    allowed_origins: list[str] | tuple[str, ...] | None = None,
    include_ui: bool = True,
    json_response: bool = True,
) -> Starlette:
    """Create the public, zero-local-disk Starlette app for hosting at freemocap.org/mcp."""
    hosts = allowed_hosts or _split_csv_env("FREEMOCAP_MCP_ALLOWED_HOSTS") or DEFAULT_PUBLIC_ALLOWED_HOSTS
    origins = allowed_origins or _split_csv_env("FREEMOCAP_MCP_ALLOWED_ORIGINS") or DEFAULT_PUBLIC_ALLOWED_ORIGINS
    base_url = public_base_url or os.environ.get("FREEMOCAP_MCP_PUBLIC_URL") or "https://freemocap.org"

    security = default_transport_security(
        allowed_hosts=hosts,
        allowed_origins=origins,
        enable_dns_rebinding_protection=True,
    )
    app = create_standalone_starlette_app(
        knowledge_db=knowledge_db,
        knowledge_only=True,
        streamable_http_path=streamable_http_path,
        include_ui=include_ui,
        public_base_url=base_url,
        stateless_http=True,
        json_response=json_response,
        transport_security=security,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )
    return app
