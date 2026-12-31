# Public, knowledge-only FreeMoCap MCP container for hosting at freemocap.org/mcp
#
# Build from the repository root (`repos/mcp`):
#   docker build -f deploy/Dockerfile -t freemocap-mcp:public .
#
# Run locally:
#   docker run --rm -p 8080:8080 freemocap-mcp:public

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    FREEMOCAP_MCP_PUBLIC_URL=https://freemocap.org

WORKDIR /app

# Install package and runtime dependencies directly into the container environment.
COPY pyproject.toml README.md ./
COPY freemocap_mcp ./freemocap_mcp

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

# Run unprivileged with zero access to host recordings or logs.
RUN useradd --create-home --shell /usr/sbin/nologin mcpuser \
    && chown -R mcpuser:mcpuser /app

USER mcpuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/healthz', timeout=3)"

CMD ["sh", "-c", "exec freemocap-mcp serve --knowledge-only --host 0.0.0.0 --port ${PORT:-8080} --public-url ${FREEMOCAP_MCP_PUBLIC_URL:-https://freemocap.org}"]
