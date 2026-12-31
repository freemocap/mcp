"""End-to-end tests for Milestone 6: stdio CLI, public knowledge-only mode, and llms.txt."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from mcp.server.fastmcp import FastMCP

from freemocap_mcp import cli
from freemocap_mcp.server import create_mcp_server, create_public_knowledge_app

LOCAL_ONLY_TOOLS = {
    "get_server_health",
    "list_logs",
    "read_logs",
    "list_recordings",
    "inspect_recording",
}
EXPECTED_PUBLIC_TOOLS = {
    "search_knowledge",
    "search_evidence",
    "get_node",
    "get_repo_context",
}
EXPECTED_PUBLIC_PROMPTS = {
    "contributor_briefing",
    "learn_freemocap",
}


def _mcp_headers(host: str = "freemocap.org") -> dict[str, str]:
    return {
        "Host": host,
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }


def _decode_mcp_body(response: httpx.Response) -> dict[str, Any]:
    ctype = response.headers.get("content-type", "")
    if "application/json" in ctype:
        return response.json()
    for line in response.text.splitlines():
        if line.startswith("data:"):
            payload = line.removeprefix("data:").strip()
            if payload:
                return json.loads(payload)
    raise AssertionError(f"Could not decode MCP payload from {ctype!r}: {response.text[:300]!r}")


async def test_knowledge_only_server_exposes_zero_local_tools_or_logs() -> None:
    mcp = create_mcp_server(knowledge_only=True)
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    assert tool_names == EXPECTED_PUBLIC_TOOLS
    assert tool_names.isdisjoint(LOCAL_ONLY_TOOLS)

    resources = await mcp.list_resources()
    resource_uris = {str(r.uri) for r in resources}
    assert "freemocap://logs/latest" not in resource_uris
    assert "freemocap://invariants" in resource_uris
    assert "freemocap://graph.json" in resource_uris

    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    assert prompt_names == EXPECTED_PUBLIC_PROMPTS


async def test_public_knowledge_app_http_endpoints_and_host_security() -> None:
    app = create_public_knowledge_app(public_base_url="https://freemocap.org")

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://freemocap.org") as client:
            health = await client.get("/healthz", headers={"Host": "freemocap.org"})
            assert health.status_code == 200
            hdata = health.json()
            assert hdata["status"] == "ok"
            assert hdata["mode"] == "knowledge-only"
            assert hdata["knowledge_available"] is True
            assert hdata["node_count"] >= 150
            assert hdata["evidence_count"] >= 200

            llms = await client.get("/llms.txt", headers={"Host": "freemocap.org"})
            assert llms.status_code == 200
            assert "# FreeMoCap" in llms.text
            assert "https://freemocap.org/mcp" in llms.text
            assert "https://freemocap.org/mcp/ui" in llms.text
            assert "## Non-Negotiable Engineering Invariants" in llms.text
            assert "## Mission, Philosophy & Governance" in llms.text

            root_resp = await client.get("/", headers={"Host": "freemocap.org"}, follow_redirects=False)
            assert root_resp.status_code == 307
            assert root_resp.headers["location"] == "/mcp/ui"

            ui_resp = await client.get("/mcp/ui", headers={"Host": "freemocap.org"})
            assert ui_resp.status_code == 200
            assert "FreeMoCap MCP" in ui_resp.text

            # Spoofed Host must be rejected by DNS-rebinding protection.
            spoofed = await client.post(
                "/mcp",
                headers=_mcp_headers(host="evil.example"),
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "test", "version": "0.1"},
                    },
                },
            )
            assert spoofed.status_code == 421

            # Legitimate public Host works over stateless Streamable HTTP.
            init = await client.post(
                "/mcp",
                headers=_mcp_headers(host="freemocap.org"),
                json={
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "pytest", "version": "0.1"},
                    },
                },
            )
            assert init.status_code == 200
            init_payload = _decode_mcp_body(init)
            assert init_payload["result"]["serverInfo"]["name"] == "FreeMoCap"

            tools_resp = await client.post(
                "/mcp",
                headers=_mcp_headers(host="freemocap.org"),
                json={"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}},
            )
            assert tools_resp.status_code == 200
            listed_tools = {t["name"] for t in _decode_mcp_body(tools_resp)["result"]["tools"]}
            assert listed_tools == EXPECTED_PUBLIC_TOOLS

            search_resp = await client.post(
                "/mcp",
                headers=_mcp_headers(host="freemocap.org"),
                json={
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "search_evidence",
                        "arguments": {"query": "charuco calibration", "limit": 3},
                    },
                },
            )
            assert search_resp.status_code == 200
            search_body = _decode_mcp_body(search_resp)["result"]
            assert not search_body.get("isError", False)

            graph_resp = await client.post(
                "/mcp",
                headers=_mcp_headers(host="freemocap.org"),
                json={
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://graph.json"},
                },
            )
            assert graph_resp.status_code == 200
            graph_json = json.loads(_decode_mcp_body(graph_resp)["result"]["contents"][0]["text"])
            assert len(graph_json["nodes"]) >= 150
            assert len(graph_json["edges"]) >= 500


def test_cli_normalize_argv_defaults_to_stdio() -> None:
    assert cli._normalize_argv([]) == ["stdio"]
    assert cli._normalize_argv(["--knowledge-only"]) == ["stdio", "--knowledge-only"]
    assert cli._normalize_argv(["serve", "--port", "9000"]) == ["serve", "--port", "9000"]
    assert cli._normalize_argv(["--version"]) == ["--version"]


def test_cli_info_llms_txt_and_obsidian_export(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["info", "--json"]) == 0
    info_data = json.loads(capsys.readouterr().out)
    assert info_data["stats"]["available"] is True
    assert "stdio_uv_local_checkout" in info_data["client_configs"]
    assert "streamable_http_public" in info_data["client_configs"]

    llms_out = tmp_path / "llms.txt"
    assert cli.main(["llms-txt", "--base-url", "https://example.org", "--out", str(llms_out)]) == 0
    text = llms_out.read_text(encoding="utf-8")
    assert "https://example.org/mcp" in text
    assert "## Polyrepo Architecture" in text

    vault_out = tmp_path / "vault"
    assert cli.main(["obsidian-export", "--out", str(vault_out), "--no-stubs", "--no-evidence"]) == 0
    assert (vault_out / "00-Home.md").is_file()
    assert (vault_out / ".obsidian" / "graph.json").is_file()


def test_cli_stdio_wires_knowledge_only_and_calls_fastmcp_run(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_run(self: FastMCP, transport: str = "stdio", **kwargs: Any) -> None:
        captured["transport"] = transport
        captured["instructions"] = self.instructions
        captured["tool_names"] = set(self._tool_manager._tools.keys())

    monkeypatch.setattr(FastMCP, "run", fake_run)
    rc = cli.main(["--knowledge-only"])
    assert rc == 0
    assert captured["transport"] == "stdio"
    assert captured["tool_names"] == EXPECTED_PUBLIC_TOOLS
    assert "Public read-only" in captured["instructions"]


def test_python_module_entrypoint_version() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "freemocap_mcp", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "freemocap-mcp" in proc.stdout
