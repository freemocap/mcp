"""FreeMoCap Model Context Protocol (MCP) server."""

__version__ = "0.1.0"

from freemocap_mcp.knowledge import (
    BUNDLED_KNOWLEDGE_DB_PATH,
    BuildStats,
    EvidenceHit,
    KnowledgeIndex,
    build_from_docs_repo,
    compile_corpus_to_sqlite,
    resolve_default_knowledge_db,
)
from freemocap_mcp.obsidian_export import ObsidianExportStats, export_obsidian_vault
from freemocap_mcp.runtime import (
    DefaultLocalRuntimeProvider,
    FreeMoCapRuntimeProvider,
    ServerHealthSnapshot,
)
from freemocap_mcp.server import (
    DEFAULT_LOCAL_ALLOWED_HOSTS,
    DEFAULT_LOCAL_ALLOWED_ORIGINS,
    DEFAULT_PUBLIC_ALLOWED_HOSTS,
    DEFAULT_PUBLIC_ALLOWED_ORIGINS,
    MCPAppHandle,
    create_mcp_asgi_app,
    create_mcp_server,
    create_public_knowledge_app,
    create_standalone_starlette_app,
    default_transport_security,
    mount_mcp_routes,
)

__all__ = [
    "BUNDLED_KNOWLEDGE_DB_PATH",
    "BuildStats",
    "DEFAULT_LOCAL_ALLOWED_HOSTS",
    "DEFAULT_LOCAL_ALLOWED_ORIGINS",
    "DEFAULT_PUBLIC_ALLOWED_HOSTS",
    "DEFAULT_PUBLIC_ALLOWED_ORIGINS",
    "DefaultLocalRuntimeProvider",
    "EvidenceHit",
    "FreeMoCapRuntimeProvider",
    "KnowledgeIndex",
    "MCPAppHandle",
    "ObsidianExportStats",
    "ServerHealthSnapshot",
    "__version__",
    "build_from_docs_repo",
    "compile_corpus_to_sqlite",
    "create_mcp_asgi_app",
    "create_mcp_server",
    "create_public_knowledge_app",
    "create_standalone_starlette_app",
    "default_transport_security",
    "export_obsidian_vault",
    "mount_mcp_routes",
    "resolve_default_knowledge_db",
]
