"""Static HTTP routes serving the self-contained /mcp/ui human portal."""

from __future__ import annotations

from pathlib import Path

from starlette.requests import Request
from starlette.responses import HTMLResponse, Response
from starlette.routing import Route

UI_STATIC_DIR = Path(__file__).parent / "ui"

_ALLOWED_ASSETS: dict[str, str] = {
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
}


def build_ui_routes(*, mcp_base_path: str = "/mcp") -> list[Route]:
    """Build Starlette routes serving the offline human portal at `<mcp_base_path>/ui`."""
    clean_base = mcp_base_path.rstrip("/")
    ui_base = f"{clean_base}/ui" if clean_base else "/ui"
    mcp_endpoint = clean_base or "/mcp"

    async def serve_index(_request: Request) -> Response:
        index_path = UI_STATIC_DIR / "index.html"
        if not index_path.is_file():
            return HTMLResponse("<h1>FreeMoCap MCP UI assets not found.</h1>", status_code=500)
        html = index_path.read_text(encoding="utf-8")
        html = html.replace("__MCP_ENDPOINT__", mcp_endpoint).replace("__UI_BASE__", ui_base)
        return HTMLResponse(
            content=html,
            headers={"Cache-Control": "no-cache"},
        )

    async def serve_asset(request: Request) -> Response:
        asset_name = request.path_params.get("asset_name", "")
        media_type = _ALLOWED_ASSETS.get(asset_name)
        if media_type is None:
            return Response("Not found", status_code=404)
        asset_path = UI_STATIC_DIR / asset_name
        if not asset_path.is_file():
            return Response("Not found", status_code=404)
        return Response(
            content=asset_path.read_bytes(),
            media_type=media_type,
            headers={"Cache-Control": "no-cache"},
        )

    return [
        Route(ui_base, endpoint=serve_index, methods=["GET"], include_in_schema=False),
        Route(f"{ui_base}/", endpoint=serve_index, methods=["GET"], include_in_schema=False),
        Route(
            f"{ui_base}/assets/{{asset_name}}",
            endpoint=serve_asset,
            methods=["GET"],
            include_in_schema=False,
        ),
    ]
