"""FastMCP server assembly, Streamable HTTP mounting, and localhost security defaults."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import StreamableHTTPASGIApp
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.routing import Route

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
    name: str = DEFAULT_SERVER_NAME,
    instructions: str = DEFAULT_SERVER_INSTRUCTIONS,
    streamable_http_path: str = "/mcp",
    stateless_http: bool = False,
    json_response: bool = False,
    transport_security: TransportSecuritySettings | None = None,
    register_callbacks: tuple[Callable[[FastMCP, FreeMoCapRuntimeProvider], None], ...] = (),
) -> FastMCP:
    """Construct a configured FastMCP instance bound to a runtime provider."""
    resolved_provider = provider if provider is not None else DefaultLocalRuntimeProvider()
    security = transport_security if transport_security is not None else default_transport_security()
    knowledge_index = KnowledgeIndex(knowledge_db)

    mcp = FastMCP(
        name=name,
        instructions=instructions,
        streamable_http_path=streamable_http_path,
        stateless_http=stateless_http,
        json_response=json_response,
        transport_security=security,
    )

    register_health_tools(mcp, resolved_provider)
    register_log_tools(mcp, resolved_provider)
    register_recording_tools(mcp, resolved_provider)
    register_knowledge_tools(mcp, knowledge_index)
    register_prompts(mcp)

    for register in register_callbacks:
        register(mcp, resolved_provider)

    return mcp


def create_mcp_asgi_app(
    provider: FreeMoCapRuntimeProvider | None = None,
    *,
    knowledge_db: Path | None = None,
    name: str = DEFAULT_SERVER_NAME,
    instructions: str = DEFAULT_SERVER_INSTRUCTIONS,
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


def create_standalone_starlette_app(
    provider: FreeMoCapRuntimeProvider | None = None,
    *,
    streamable_http_path: str = "/mcp",
    include_ui: bool = True,
) -> Starlette:
    """Create a runnable standalone Starlette Streamable HTTP app (e.g. for uvicorn --factory)."""
    handle = create_mcp_asgi_app(provider, streamable_http_path=streamable_http_path)
    if include_ui:
        handle.asgi_app.router.routes.extend(build_ui_routes(mcp_base_path=streamable_http_path))
    return handle.asgi_app
