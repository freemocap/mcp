"""Runtime provider protocol decoupling freemocap-mcp from FreeMoCap Core."""

from __future__ import annotations

import os
import platform
import sys
import time
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from freemocap_mcp import __version__ as MCP_VERSION

FREEMOCAP_BASE_FOLDER_ENV_VAR = "FREEMOCAP_BASE_FOLDER"
SKELLYLOGS_LOG_DIR_ENV_VAR = "SKELLYLOGS_LOG_DIR"


class ServerHealthSnapshot(BaseModel):
    """Read-only snapshot of the host FreeMoCap server or local standalone runtime."""

    status: Literal["ok", "degraded", "standalone"] = "standalone"
    server_mode: Literal["attached", "standalone", "hosted"] = "standalone"
    mcp_version: str = MCP_VERSION
    freemocap_version: str | None = None
    uptime_seconds: float | None = None
    python_version: str = Field(default_factory=lambda: platform.python_version())
    platform: str = Field(default_factory=lambda: platform.platform())
    log_dir: str | None = None
    active_log_file: str | None = None
    data_dir: str | None = None
    recordings_dir: str | None = None
    active_tasks: list[str] = Field(default_factory=list)
    connected_cameras: int | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class FreeMoCapRuntimeProvider(Protocol):
    """Interface injected by FreeMoCap Core so freemocap-mcp never imports Core."""

    def get_log_dir(self) -> Path: ...

    def get_active_log_file(self) -> Path | None: ...

    def get_data_dir(self) -> Path: ...

    def get_recordings_dir(self) -> Path: ...

    def get_server_health(self) -> ServerHealthSnapshot: ...


class DefaultLocalRuntimeProvider:
    """Default local-filesystem provider used when running outside FreeMoCap Core."""

    def __init__(
        self,
        *,
        log_dir: Path | None = None,
        active_log_file: Path | None = None,
        data_dir: Path | None = None,
        recordings_dir: Path | None = None,
        freemocap_version: str | None = None,
    ) -> None:
        self._started_at = time.monotonic()
        if data_dir is not None:
            resolved_data_dir = Path(data_dir)
        elif env_base := os.environ.get(FREEMOCAP_BASE_FOLDER_ENV_VAR):
            resolved_data_dir = Path(env_base)
        else:
            resolved_data_dir = Path.home() / "freemocap_data"
        self._data_dir = resolved_data_dir
        self._recordings_dir = (
            Path(recordings_dir) if recordings_dir is not None else self._data_dir / "recordings"
        )
        if log_dir is not None:
            self._log_dir = Path(log_dir)
        else:
            freemocap_logs = self._data_dir / "logs_info_and_settings" / "logs"
            if freemocap_logs.exists():
                self._log_dir = freemocap_logs
            elif env_logs := os.environ.get(SKELLYLOGS_LOG_DIR_ENV_VAR):
                self._log_dir = Path(env_logs) / "logs"
            else:
                self._log_dir = freemocap_logs
        self._active_log_file = Path(active_log_file) if active_log_file is not None else None
        self._freemocap_version = freemocap_version

    def get_log_dir(self) -> Path:
        return self._log_dir

    def get_active_log_file(self) -> Path | None:
        return self._active_log_file

    def get_data_dir(self) -> Path:
        return self._data_dir

    def get_recordings_dir(self) -> Path:
        return self._recordings_dir

    def get_server_health(self) -> ServerHealthSnapshot:
        return ServerHealthSnapshot(
            status="standalone",
            server_mode="standalone",
            freemocap_version=self._freemocap_version,
            uptime_seconds=round(time.monotonic() - self._started_at, 3),
            python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            log_dir=str(self._log_dir),
            active_log_file=str(self._active_log_file) if self._active_log_file is not None else None,
            data_dir=str(self._data_dir),
            recordings_dir=str(self._recordings_dir),
        )
