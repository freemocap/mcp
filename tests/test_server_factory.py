"""Tests for FreeMoCapRuntimeProvider and Streamable HTTP FastAPI mounting."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI

from freemocap_mcp import (
    DefaultLocalRuntimeProvider,
    FreeMoCapRuntimeProvider,
    create_mcp_asgi_app,
    mount_mcp_routes,
)


def _initialize_payload() -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "pytest-client", "version": "0.1.0"},
        },
    }


def test_default_provider_satisfies_protocol(tmp_path: Path) -> None:
    provider = DefaultLocalRuntimeProvider(log_dir=tmp_path / "logs", data_dir=tmp_path / "data")
    assert isinstance(provider, FreeMoCapRuntimeProvider)
    assert provider.get_log_dir() == tmp_path / "logs"
    assert provider.get_recordings_dir() == tmp_path / "data" / "recordings"
    health = provider.get_server_health()
    assert health.status == "standalone"
    assert health.server_mode == "standalone"


async def test_mount_mcp_routes_on_fastapi_handles_initialize_and_security(tmp_path: Path) -> None:
    provider = DefaultLocalRuntimeProvider(log_dir=tmp_path / "logs", data_dir=tmp_path / "data")
    handle = create_mcp_asgi_app(provider, json_response=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with handle.lifespan():
            yield

    app = FastAPI(lifespan=lifespan)
    mount_mcp_routes(app, handle, path="/mcp")

    headers = {
        "Host": "127.0.0.1:8000",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            response = await client.post("/mcp", json=_initialize_payload(), headers=headers)
            assert response.status_code == 200
            body = response.json()
            assert body["result"]["serverInfo"]["name"] == "FreeMoCap"

            bad_host = await client.post(
                "/mcp",
                json=_initialize_payload(),
                headers={**headers, "Host": "evil.example.com"},
            )
            assert bad_host.status_code == 421

            bad_origin = await client.post(
                "/mcp",
                json=_initialize_payload(),
                headers={**headers, "Origin": "https://evil.example.com"},
            )
            assert bad_origin.status_code == 403
