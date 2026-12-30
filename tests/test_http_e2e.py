"""End-to-end Streamable HTTP tests mounting freemocap-mcp onto a FastAPI app."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI

from freemocap_mcp import (
    ServerHealthSnapshot,
    create_mcp_asgi_app,
    mount_mcp_routes,
)


class _AttachedFakeProvider:
    def __init__(self, *, log_dir: Path, active_log: Path, data_dir: Path) -> None:
        self._log_dir = log_dir
        self._active_log = active_log
        self._data_dir = data_dir

    def get_log_dir(self) -> Path:
        return self._log_dir

    def get_active_log_file(self) -> Path | None:
        return self._active_log

    def get_data_dir(self) -> Path:
        return self._data_dir

    def get_recordings_dir(self) -> Path:
        return self._data_dir / "recordings"

    def get_server_health(self) -> ServerHealthSnapshot:
        return ServerHealthSnapshot(
            status="ok",
            server_mode="attached",
            freemocap_version="v2.0.0-alpha.26",
            uptime_seconds=42.5,
            log_dir=str(self._log_dir),
            active_log_file=str(self._active_log),
            data_dir=str(self._data_dir),
            recordings_dir=str(self._data_dir / "recordings"),
            active_tasks=["posthoc:demo_session"],
            connected_cameras=3,
            extra={"gpu_backend": "cuda"},
        )


def _seed_workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    data_dir = tmp_path / "freemocap_data"
    log_dir = data_dir / "logs_info_and_settings" / "logs"
    log_dir.mkdir(parents=True)
    active_log = log_dir / "log_2026-12-29T12_00_00ms000_gmt-5.log"
    active_log.write_text(
        "\n".join(
            [
                "└>> Server ready |  SUCCESS |  +0.012s |  freemocap.app.start():40 |  2026-12-29T12:00:00.012 |  PID:99:Main |  TID:1:Main",
                "└>> Camera 3 exposure drift |  WARNING |  +1.000s |  skellycam.cam.check():91 |  2026-12-29T12:00:01.012 |  PID:99:Main |  TID:4:Cam3",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    rec = data_dir / "recordings" / "demo_session"
    (rec / "videos" / "synchronized").mkdir(parents=True)
    (rec / "videos" / "synchronized" / "cam_0.mp4").write_bytes(b"mp4")
    (rec / "videos" / "synchronized" / "cam_1.mp4").write_bytes(b"mp4")
    (rec / "demo_session_calibration.toml").write_text(
        "\n".join(
            [
                "[metadata]",
                "reprojection_error_px = 0.61",
                "n_observations_used = 250",
                "aligned = true",
                '["cam_0"]',
                'name = "cam_0"',
                "index = 0",
                "size = [720, 1280]",
                "matrix = [[800.0, 0.0, 360.0], [0.0, 800.0, 640.0], [0.0, 0.0, 1.0]]",
                "distortions = [0.0, 0.0, 0.0, 0.0, 0.0]",
                "rotation = [0.0, 0.0, 0.0]",
                "translation = [0.0, 0.0, 0.0]",
                '["cam_1"]',
                'name = "cam_1"',
                "index = 1",
                "size = [720, 1280]",
                "matrix = [[800.0, 0.0, 360.0], [0.0, 800.0, 640.0], [0.0, 0.0, 1.0]]",
                "distortions = [0.0, 0.0, 0.0, 0.0, 0.0]",
                "rotation = [0.0, 0.0, 0.0]",
                "translation = [0.0, 0.0, 0.0]",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return log_dir, active_log, data_dir


def _extract_tool_json(rpc_response: dict) -> dict:
    result = rpc_response["result"]
    if "structuredContent" in result and isinstance(result["structuredContent"], dict):
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


async def test_fastapi_mounted_mcp_end_to_end_session(tmp_path: Path) -> None:
    log_dir, active_log, data_dir = _seed_workspace(tmp_path)
    provider = _AttachedFakeProvider(log_dir=log_dir, active_log=active_log, data_dir=data_dir)
    handle = create_mcp_asgi_app(provider, json_response=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with handle.lifespan():
            yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/health")
    async def host_health():
        return {"host": "ok"}

    mount_mcp_routes(app, handle, path="/mcp")

    base_headers = {
        "Host": "127.0.0.1:8000",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }

    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            host_resp = await client.get("/health", headers={"Host": "127.0.0.1:8000"})
            assert host_resp.status_code == 200
            assert host_resp.json() == {"host": "ok"}

            init_resp = await client.post(
                "/mcp",
                headers=base_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "e2e-test", "version": "1.0.0"},
                    },
                },
            )
            assert init_resp.status_code == 200
            session_id = init_resp.headers.get("mcp-session-id")
            assert session_id
            session_headers = {**base_headers, "mcp-session-id": session_id}

            notif_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
            assert notif_resp.status_code in (200, 202)

            tools_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert tools_resp.status_code == 200
            tool_names = {tool["name"] for tool in tools_resp.json()["result"]["tools"]}
            assert tool_names == {
                "get_server_health",
                "list_logs",
                "read_logs",
                "list_recordings",
                "inspect_recording",
                "search_knowledge",
                "search_evidence",
                "get_node",
                "get_repo_context",
            }

            health_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "get_server_health", "arguments": {}},
                },
            )
            health_data = _extract_tool_json(health_resp.json())
            assert health_data["status"] == "ok"
            assert health_data["server_mode"] == "attached"
            assert health_data["freemocap_version"] == "v2.0.0-alpha.26"
            assert health_data["connected_cameras"] == 3
            assert health_data["extra"]["gpu_backend"] == "cuda"

            logs_resp = await client.post(
                "/mcp/",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "read_logs", "arguments": {"min_level": "WARNING"}},
                },
            )
            assert logs_resp.status_code == 200
            logs_data = _extract_tool_json(logs_resp.json())
            assert logs_data["returned_entries"] == 1
            assert logs_data["entries"][0]["level"] == "WARNING"

            recs_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "inspect_recording", "arguments": {"recording_id": "demo_session"}},
                },
            )
            rec_data = _extract_tool_json(recs_resp.json())
            assert rec_data["exists"] is True
            assert rec_data["calibration"]["quality_assessment"] == "good"
            assert rec_data["calibration"]["reprojection_error_px"] == 0.61

            res_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://logs/latest"},
                },
            )
            assert res_resp.status_code == 200
            res_text = res_resp.json()["result"]["contents"][0]["text"]
            assert "Camera 3 exposure drift" in res_text

            search_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {
                        "name": "search_knowledge",
                        "arguments": {"query": "calibration ChArUco", "audience": "student", "limit": 5},
                    },
                },
            )
            search_data = _extract_tool_json(search_resp.json())
            assert search_data["available"] is True
            assert search_data["count"] >= 1

            repo_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {"name": "get_repo_context", "arguments": {"repo_id": "skellycam"}},
                },
            )
            repo_data = _extract_tool_json(repo_resp.json())
            assert repo_data["found"] is True
            assert repo_data["repo"]["id"] == "skellycam"

            map_resp = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://map"},
                },
            )
            assert map_resp.status_code == 200
            assert "FreeMoCap Polyrepo Architecture Map" in map_resp.json()["result"]["contents"][0]["text"]

            node_res = await client.post(
                "/mcp",
                headers=session_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "resources/read",
                    "params": {"uri": "freemocap://node/concepts/calibration"},
                },
            )
            assert node_res.status_code == 200
            assert "Why calibration matters" in node_res.json()["result"]["contents"][0]["text"]

            ui_resp = await client.get("/mcp/ui", headers={"Host": "127.0.0.1:8000"})
            assert ui_resp.status_code == 200
            assert 'data-mcp-endpoint="/mcp"' in ui_resp.text
            assert "/mcp/ui/assets/styles.css" in ui_resp.text

            css_resp = await client.get("/mcp/ui/assets/styles.css", headers={"Host": "127.0.0.1:8000"})
            assert css_resp.status_code == 200
            assert "text/css" in css_resp.headers["content-type"]

            js_resp = await client.get("/mcp/ui/assets/app.js", headers={"Host": "127.0.0.1:8000"})
            assert js_resp.status_code == 200
            assert "BrowserMCPClient" in js_resp.text

            missing_asset = await client.get("/mcp/ui/assets/secret.py", headers={"Host": "127.0.0.1:8000"})
            assert missing_asset.status_code == 404
