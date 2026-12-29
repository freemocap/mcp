"""Read-only server health MCP tool backed by FreeMoCapRuntimeProvider."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from freemocap_mcp.runtime import FreeMoCapRuntimeProvider


def register_health_tools(mcp: FastMCP, provider: FreeMoCapRuntimeProvider) -> None:
    """Register the read-only server health snapshot tool."""

    @mcp.tool()
    def get_server_health() -> dict[str, Any]:
        """Return a read-only health and environment snapshot of the FreeMoCap runtime."""
        return provider.get_server_health().model_dump()
