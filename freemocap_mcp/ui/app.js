/* FreeMoCap MCP Human Portal — browser Streamable HTTP MCP client and views. */

(function () {
  "use strict";

  const MCP_ENDPOINT = document.body.dataset.mcpEndpoint || "/mcp";
  const FULL_MCP_URL = new URL(MCP_ENDPOINT, window.location.origin).toString();

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    if (typeof bytes !== "number" || Number.isNaN(bytes)) return "—";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function formatIsoShort(iso) {
    if (!iso) return "—";
    return String(iso).replace("T", " ").replace(/\.\d+(?=[+-]|Z|$)/, "").replace("+00:00", " UTC");
  }

  /** Lightweight, XSS-safe Markdown renderer for knowledge docs & resource summaries. */
  function renderMarkdown(markdown) {
    const lines = String(markdown || "").replace(/\r\n/g, "\n").split("\n");
    const out = [];
    let i = 0;

    function renderInline(text) {
      let s = escapeHtml(text);
      s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
      s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
      s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
      s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
      s = s.replace(/\[([^\]]+)\]\((\/[^)\s]+)\)/g, '<a href="#" data-doc-route="$2">$1</a>');
      return s;
    }

    while (i < lines.length) {
      const line = lines[i];

      if (!line.trim()) {
        i += 1;
        continue;
      }

      if (line.trim().startsWith("```")) {
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i += 1;
        }
        i += 1;
        out.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
        continue;
      }

      const heading = line.match(/^(#{1,4})\s+(.+)$/);
      if (heading) {
        const level = heading[1].length;
        out.push(`<h${level}>${renderInline(heading[2].trim())}</h${level}>`);
        i += 1;
        continue;
      }

      if (line.trim().startsWith(">")) {
        const quoteLines = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        out.push(`<blockquote>${renderInline(quoteLines.join(" "))}</blockquote>`);
        continue;
      }

      // Markdown pipe table
      if (line.includes("|") && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
        const parseRow = (row) =>
          row
            .trim()
            .replace(/^\|/, "")
            .replace(/\|$/, "")
            .split("|")
            .map((cell) => cell.trim());
        const headers = parseRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].includes("|") && lines[i].trim()) {
          rows.push(parseRow(lines[i]));
          i += 1;
        }
        const thead = `<thead><tr>${headers.map((h) => `<th>${renderInline(h)}</th>`).join("")}</tr></thead>`;
        const tbody = `<tbody>${rows
          .map((r) => `<tr>${headers.map((_, idx) => `<td>${renderInline(r[idx] || "")}</td>`).join("")}</tr>`)
          .join("")}</tbody>`;
        out.push(`<table class="data-table">${thead}${tbody}</table>`);
        continue;
      }

      // Unordered list
      if (/^\s*[-*]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*]\s+/, ""));
          i += 1;
        }
        out.push(`<ul>${items.map((item) => `<li>${renderInline(item)}</li>`).join("")}</ul>`);
        continue;
      }

      // Ordered list
      if (/^\s*\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*\d+\.\s+/, ""));
          i += 1;
        }
        out.push(`<ol>${items.map((item) => `<li>${renderInline(item)}</li>`).join("")}</ol>`);
        continue;
      }

      const paraLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !lines[i].trim().startsWith("#") &&
        !lines[i].trim().startsWith("```") &&
        !lines[i].trim().startsWith(">") &&
        !/^\s*[-*]\s+/.test(lines[i]) &&
        !/^\s*\d+\.\s+/.test(lines[i])
      ) {
        paraLines.push(lines[i].trim());
        i += 1;
      }
      out.push(`<p>${renderInline(paraLines.join(" "))}</p>`);
    }

    return out.join("\n");
  }

  /** Browser Streamable HTTP MCP client speaking JSON-RPC 2.0 over /mcp. */
  class BrowserMCPClient {
    constructor(endpoint) {
      this.endpoint = endpoint;
      this.sessionId = null;
      this.nextId = 1;
      this.serverInfo = null;
      this.initPromise = null;
    }

    async ensureInitialized() {
      if (this.sessionId) return;
      if (!this.initPromise) {
        this.initPromise = this._initialize().finally(() => {
          this.initPromise = null;
        });
      }
      await this.initPromise;
    }

    async _initialize() {
      const payload = {
        jsonrpc: "2.0",
        id: this.nextId++,
        method: "initialize",
        params: {
          protocolVersion: "2025-03-26",
          capabilities: {},
          clientInfo: { name: "freemocap-mcp-portal", version: "0.1.0" },
        },
      };
      const { response, data } = await this._rawPost(payload, false);
      this.sessionId = response.headers.get("mcp-session-id") || response.headers.get("Mcp-Session-Id");
      this.serverInfo = data?.result?.serverInfo || null;

      await this._rawPost(
        { jsonrpc: "2.0", method: "notifications/initialized" },
        true,
        true
      );
    }

    async _rawPost(payload, includeSession, allowEmpty = false) {
      const headers = {
        "Content-Type": "application/json",
        Accept: "application/json, text/event-stream",
      };
      if (includeSession && this.sessionId) {
        headers["mcp-session-id"] = this.sessionId;
      }

      const response = await fetch(this.endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const text = await response.text().catch(() => "");
        const err = new Error(`MCP HTTP ${response.status}: ${text || response.statusText}`);
        err.status = response.status;
        throw err;
      }

      if (allowEmpty || response.status === 202) {
        return { response, data: null };
      }

      const contentType = response.headers.get("content-type") || "";
      const text = await response.text();
      if (!text.trim()) return { response, data: null };

      let data = null;
      if (contentType.includes("application/json")) {
        data = JSON.parse(text);
      } else {
        for (const line of text.split(/\r?\n/)) {
          if (line.startsWith("data:")) {
            const chunk = line.slice(5).trim();
            if (chunk) data = JSON.parse(chunk);
          }
        }
      }

      if (data && data.error) {
        throw new Error(`MCP error ${data.error.code}: ${data.error.message}`);
      }
      return { response, data };
    }

    async request(method, params = {}) {
      await this.ensureInitialized();
      const payload = { jsonrpc: "2.0", id: this.nextId++, method, params };
      try {
        const { data } = await this._rawPost(payload, true);
        return { request: payload, response: data };
      } catch (err) {
        if (err && (err.status === 404 || err.status === 400)) {
          this.sessionId = null;
          await this.ensureInitialized();
          const retryPayload = { jsonrpc: "2.0", id: this.nextId++, method, params };
          const { data } = await this._rawPost(retryPayload, true);
          return { request: retryPayload, response: data };
        }
        throw err;
      }
    }

    async listTools() {
      const { response } = await this.request("tools/list", {});
      return response?.result?.tools || [];
    }

    async listResources() {
      const { response } = await this.request("resources/list", {});
      return response?.result?.resources || [];
    }

    async listResourceTemplates() {
      const { response } = await this.request("resources/templates/list", {});
      return response?.result?.resourceTemplates || [];
    }

    async listPrompts() {
      const { response } = await this.request("prompts/list", {});
      return response?.result?.prompts || [];
    }

    async getPrompt(name, args = {}) {
      const trace = await this.request("prompts/get", { name, arguments: args });
      return { result: trace.response?.result || {}, trace };
    }

    async callTool(name, args = {}) {
      const trace = await this.request("tools/call", { name, arguments: args });
      const result = trace.response?.result || {};
      let parsed = null;
      if (result.structuredContent && typeof result.structuredContent === "object") {
        parsed = result.structuredContent;
      } else if (Array.isArray(result.content) && result.content[0]?.text) {
        try {
          parsed = JSON.parse(result.content[0].text);
        } catch {
          parsed = { text: result.content[0].text };
        }
      }
      return { data: parsed, trace };
    }

    async readResource(uri) {
      const trace = await this.request("resources/read", { uri });
      const contents = trace.response?.result?.contents || [];
      return { text: contents[0]?.text || "", contents, trace };
    }
  }

  const client = new BrowserMCPClient(MCP_ENDPOINT);

  const state = {
    activeView: "knowledge",
    tools: [],
    resources: [],
    resourceTemplates: [],
    prompts: [],
    repos: [],
    selectedNodeId: null,
    selectedAudience: "",
    selectedLogFile: null,
    selectedRecordingId: null,
    logsLoaded: false,
    recordingsLoaded: false,
  };

  // DOM references
  const $ = (id) => document.getElementById(id);

  function setConnectionState(kind, label) {
    const pill = $("connectionPill");
    pill.dataset.state = kind;
    $("connectionText").textContent = label;
  }

  function showError(message) {
    $("errorBannerText").textContent = message;
    $("errorBanner").hidden = false;
  }

  function clearError() {
    $("errorBanner").hidden = true;
    $("errorBannerText").textContent = "";
  }

  function setupConnectDrawer() {
    $("endpointChip").textContent = FULL_MCP_URL;
    $("connectUrlInline").textContent = FULL_MCP_URL;
    $("connectUrlInput").value = FULL_MCP_URL;
    $("connectJsonSnippet").textContent = JSON.stringify(
      {
        mcpServers: {
          freemocap: {
            url: FULL_MCP_URL,
          },
        },
      },
      null,
      2
    );

    $("toggleConnectBtn").addEventListener("click", () => {
      const drawer = $("connectDrawer");
      const opening = drawer.hidden;
      drawer.hidden = !opening;
      $("toggleConnectBtn").setAttribute("aria-expanded", String(opening));
    });

    document.querySelectorAll("[data-copy-target]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const target = $(btn.dataset.copyTarget);
        const text = target.value !== undefined ? target.value : target.textContent;
        const original = btn.textContent;
        try {
          await navigator.clipboard.writeText(text);
          btn.textContent = "Copied";
          window.setTimeout(() => {
            btn.textContent = original;
          }, 1400);
        } catch {
          showError("Clipboard copy failed; select and copy the snippet manually.");
        }
      });
    });
  }

  function setupTabs() {
    document.querySelectorAll(".nav-tab").forEach((tab) => {
      tab.addEventListener("click", () => switchView(tab.dataset.view));
    });
  }

  async function switchView(viewName) {
    state.activeView = viewName;
    document.querySelectorAll(".nav-tab").forEach((tab) => {
      const active = tab.dataset.view === viewName;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".view-panel").forEach((panel) => {
      const active = panel.id === `view-${viewName}`;
      panel.hidden = !active;
      panel.classList.toggle("is-active", active);
    });

    if (viewName === "logs" && !state.logsLoaded) {
      await loadLogsView();
    } else if (viewName === "recordings" && !state.recordingsLoaded) {
      await loadRecordingsView();
    }
  }

  function renderHealthRibbon(health, mapText) {
    const items = [];
    const modeLabel = health.server_mode === "attached" ? "Attached to FreeMoCap Core" : "Standalone MCP";
    items.push({ k: "Mode", v: modeLabel });
    if (health.freemocap_version) items.push({ k: "FreeMoCap", v: health.freemocap_version });
    items.push({ k: "MCP", v: `v${health.mcp_version || "0.1.0"}` });
    if (health.extra?.port) items.push({ k: "Port", v: String(health.extra.port) });
    if (health.connected_cameras !== null && health.connected_cameras !== undefined) {
      items.push({ k: "Cameras", v: String(health.connected_cameras) });
    }
    if (Array.isArray(health.active_tasks)) {
      items.push({ k: "Active tasks", v: String(health.active_tasks.length) });
    }
    const indexMatch = String(mapText || "").match(/Indexed nodes:\*\*\s*(\d+)\s*\|\s*\*\*Edges:\*\*\s*(\d+)(?:\s*\|\s*\*\*Evidence claims:\*\*\s*(\d+))?/);
    if (indexMatch) {
      const evPart = indexMatch[3] ? ` · ${indexMatch[3]} quotes` : "";
      items.push({ k: "Knowledge", v: `${indexMatch[1]} nodes · ${indexMatch[2]} edges${evPart}` });
    }
    items.push({ k: "Tools", v: String(state.tools.length) });
    if (state.prompts.length) items.push({ k: "Prompts", v: String(state.prompts.length) });

    $("healthItems").innerHTML = items
      .map(
        (item) =>
          `<span class="health-kv"><span class="k">${escapeHtml(item.k)}</span><span class="v">${escapeHtml(item.v)}</span></span>`
      )
      .join("");
  }

  /** Parse repos table rows out of freemocap://map markdown for interactive tiles. */
  function parseReposFromMap(mapMarkdown) {
    const repos = [];
    for (const line of String(mapMarkdown || "").split(/\r?\n/)) {
      if (!line.startsWith("|")) continue;
      if (line.includes("---")) continue;
      const cells = line
        .replace(/^\|/, "")
        .replace(/\|$/, "")
        .split("|")
        .map((c) => c.trim());
      if (cells.length < 5 || cells[0] === "Repo") continue;
      const idMatch = cells[0].match(/`([^`]+)`/);
      const nameMatch = cells[0].match(/\(([^)]+)\)/);
      if (!idMatch) continue;
      repos.push({
        id: idMatch[1],
        name: nameMatch ? nameMatch[1] : idMatch[1],
        tier: cells[1],
        responsibility: cells[2],
        consumes: cells[3],
        produces: cells[4],
      });
    }
    return repos;
  }

  function populateRepoSelect(repos) {
    const sel = $("repoFilterSelect");
    const current = sel.value;
    sel.innerHTML =
      '<option value="">All repos</option>' +
      repos.map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.name)} (${escapeHtml(r.id)})</option>`).join("");
    sel.value = current;
  }

  function renderPolyrepoMapView(mapText) {
    state.selectedNodeId = null;
    const repos = state.repos;
    const tilesHtml = repos
      .map(
        (r) => `
          <button type="button" class="repo-tile" data-repo-id="${escapeHtml(r.id)}">
            <div class="repo-tile-head">
              <span class="repo-tile-name">${escapeHtml(r.name)}</span>
              <span class="badge ${r.tier === "core" ? "badge-teal" : ""}">${escapeHtml(r.tier)}</span>
            </div>
            <div class="repo-tile-desc">${escapeHtml(r.responsibility)}</div>
            <div class="list-item-meta">
              <span><code>${escapeHtml(r.id)}</code></span>
              ${r.produces && r.produces !== "—" ? `<span>produces ${escapeHtml(r.produces)}</span>` : ""}
            </div>
          </button>`
      )
      .join("");

    $("knowledgeContent").innerHTML = `
      <div class="reader-prose">
        <h1>FreeMoCap Polyrepo Architecture Map</h1>
        <p class="muted">Live view of <code>freemocap://map</code>. Click any repository tile to inspect its boundaries, data contracts, and federated docs.</p>
        <div class="repo-grid">${tilesHtml}</div>
        ${renderMarkdown(mapText.replace(/^#\s+.+\n+/, ""))}
      </div>
    `;

    $("knowledgeNeighbors").innerHTML =
      '<p class="muted small" style="padding: 8px;">Select a repository tile or search result to explore its incoming and outgoing graph links.</p>';

    $("knowledgeContent").querySelectorAll("[data-repo-id]").forEach((tile) => {
      tile.addEventListener("click", () => openRepoContext(tile.dataset.repoId));
    });
  }

  async function openRepoContext(repoId) {
    clearError();
    try {
      const { data } = await client.callTool("get_repo_context", { repo_id: repoId });
      if (!data?.found || !data.repo) {
        showError(`Repository "${repoId}" was not found in the knowledge index.`);
        return;
      }
      const r = data.repo;
      state.selectedNodeId = `repo/${r.id}`;

      const upstreamHtml = r.upstream_repos.length
        ? r.upstream_repos
            .map(
              (u) =>
                `<button type="button" class="chip" data-open-repo="${escapeHtml(u.repo_id)}">${escapeHtml(u.repo_id)} · ${escapeHtml(u.artifact || "")}</button>`
            )
            .join(" ")
        : '<span class="muted">None</span>';

      const downstreamHtml = r.downstream_repos.length
        ? r.downstream_repos
            .map(
              (d) =>
                `<button type="button" class="chip" data-open-repo="${escapeHtml(d.repo_id)}">${escapeHtml(d.repo_id)} · ${escapeHtml(d.artifact || "")}</button>`
            )
            .join(" ")
        : '<span class="muted">None</span>';

      const govHtml = r.governing_nodes.length
        ? `<h2>Governing Invariants &amp; Philosophy</h2><ul>${r.governing_nodes
            .map(
              (g) =>
                `<li><a href="#" data-open-node="${escapeHtml(g.node_id)}">${escapeHtml(g.title)}</a> <span class="badge badge-teal">${escapeHtml(g.relation)}</span></li>`
            )
            .join("")}</ul>`
        : "";

      const docsRows = r.docs.length
        ? `<table class="data-table">
            <thead><tr><th>Document</th><th>Type</th><th>Section</th></tr></thead>
            <tbody>
              ${r.docs
                .map(
                  (d) => `<tr>
                    <td><a href="#" data-open-node="${escapeHtml(d.node_id)}">${escapeHtml(d.title)}</a>${d.is_stub ? ' <span class="badge">stub</span>' : ""}</td>
                    <td><code>${escapeHtml(d.node_type)}</code></td>
                    <td>${escapeHtml(d.section)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>`
        : '<p class="muted">No federated docs indexed for this repository yet.</p>';

      $("knowledgeContent").innerHTML = `
        <div class="reader-prose">
          <h1>${escapeHtml(r.name)}</h1>
          <div class="meta-strip">
            <span class="badge badge-teal">${escapeHtml(r.id)}</span>
            ${r.tier ? `<span class="badge">${escapeHtml(r.tier)}</span>` : ""}
            ${r.ref ? `<span class="badge">ref: ${escapeHtml(r.ref)}</span>` : ""}
            ${r.repo_url ? `<a href="${escapeHtml(r.repo_url)}" target="_blank" rel="noopener noreferrer">GitHub</a>` : ""}
          </div>
          <p><strong>Responsibility:</strong> ${escapeHtml(r.responsibility || "—")}</p>
          <p><strong>Domain:</strong> ${escapeHtml(r.domain || "—")}</p>
          <div class="kv-grid">
            <div class="kv-cell">
              <div class="kv-cell-label">Upstream feeds</div>
              <div>${upstreamHtml}</div>
            </div>
            <div class="kv-cell">
              <div class="kv-cell-label">Downstream consumers</div>
              <div>${downstreamHtml}</div>
            </div>
          </div>
          ${govHtml}
          <h2>Indexed Documentation (${r.docs.length})</h2>
          ${docsRows}
        </div>
      `;

      wireReaderLinks($("knowledgeContent"));
      await refreshNeighborsForNode(`repo/${r.id}`);
    } catch (err) {
      showError(`Failed to load repository context: ${err.message}`);
    }
  }

  async function openNode(nodeId) {
    clearError();
    try {
      const { data } = await client.callTool("get_node", { node_id: nodeId, include_related: true });
      if (!data?.found || !data.node) {
        showError(`Node "${nodeId}" was not found.`);
        return;
      }
      const node = data.node;
      state.selectedNodeId = node.id;

      document.querySelectorAll("#knowledgeResults .list-item").forEach((el) => {
        el.classList.toggle("is-selected", el.dataset.nodeId === node.id);
      });

      const metaBadges = [
        `<span class="badge badge-teal">${escapeHtml(node.node_type)}</span>`,
        `<span class="badge">${escapeHtml(node.section)}</span>`,
        node.repo_id ? `<button type="button" class="chip" data-open-repo="${escapeHtml(node.repo_id)}">${escapeHtml(node.repo_id)}</button>` : "",
        ...(node.audience || []).map((a) => `<span class="badge">${escapeHtml(a)}</span>`),
        node.is_stub ? '<span class="badge badge-warn">stub</span>' : "",
        node.provenance ? `<span class="badge">provenance: ${escapeHtml(node.provenance)}</span>` : "",
      ]
        .filter(Boolean)
        .join("");

      const governing = Array.isArray(data.governing_context) ? data.governing_context : [];
      const governingHtml = governing.length
        ? `<div class="kv-cell" style="margin-bottom: 18px;">
            <div class="kv-cell-label">Percolated Governing Invariants &amp; Philosophy</div>
            <div class="chip-row" style="margin-top: 6px;">
              ${governing
                .map(
                  (g) =>
                    `<button type="button" class="chip" data-open-node="${escapeHtml(g.node_id)}" title="${escapeHtml(g.summary || "")}">${escapeHtml(g.title)} (${escapeHtml(g.node_type)})</button>`
                )
                .join("")}
            </div>
          </div>`
        : "";

      $("knowledgeContent").innerHTML = `
        <div class="reader-prose">
          <div class="meta-strip">
            ${metaBadges}
            <span class="muted small mono">${escapeHtml(node.id)}</span>
          </div>
          ${governingHtml}
          ${renderMarkdown(node.body)}
        </div>
      `;
      wireReaderLinks($("knowledgeContent"));
      renderNeighbors(node.related || []);
    } catch (err) {
      showError(`Failed to open node "${nodeId}": ${err.message}`);
    }
  }

  async function refreshNeighborsForNode(nodeId) {
    try {
      const { data } = await client.callTool("get_node", { node_id: nodeId, include_related: true, max_chars: 1000 });
      renderNeighbors(data?.node?.related || []);
    } catch {
      renderNeighbors([]);
    }
  }

  function renderNeighbors(related) {
    const container = $("knowledgeNeighbors");
    if (!related.length) {
      container.innerHTML = '<p class="muted small" style="padding: 8px;">No directed graph edges on this node.</p>';
      return;
    }

    const grouped = new Map();
    for (const rel of related) {
      const label = `${rel.direction === "outgoing" ? "→" : "←"} ${rel.relation}`;
      if (!grouped.has(label)) grouped.set(label, []);
      grouped.get(label).push(rel);
    }

    let html = "";
    for (const [groupLabel, items] of grouped.entries()) {
      html += `<div class="neighbor-group"><div class="neighbor-group-title">${escapeHtml(groupLabel)} (${items.length})</div>`;
      for (const item of items) {
        const artifact = item.metadata?.artifact ? ` · ${item.metadata.artifact}` : "";
        html += `
          <button type="button" class="list-item" data-neighbor-id="${escapeHtml(item.node_id)}">
            <span class="list-item-title">${escapeHtml(item.title)}</span>
            <span class="list-item-meta"><code>${escapeHtml(item.node_type)}</code><span>${escapeHtml(item.node_id)}${escapeHtml(artifact)}</span></span>
          </button>`;
      }
      html += "</div>";
    }
    container.innerHTML = html;

    container.querySelectorAll("[data-neighbor-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.neighborId;
        if (target.startsWith("repo/")) {
          openRepoContext(target.slice(5));
        } else {
          openNode(target);
        }
      });
    });
  }

  function wireReaderLinks(container) {
    container.querySelectorAll("[data-open-node]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.preventDefault();
        openNode(el.dataset.openNode);
      });
    });
    container.querySelectorAll("[data-open-repo]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.preventDefault();
        openRepoContext(el.dataset.openRepo);
      });
    });
    container.querySelectorAll("[data-doc-route]").forEach((el) => {
      el.addEventListener("click", async (e) => {
        e.preventDefault();
        const route = el.dataset.docRoute.replace(/^\/+|\/+$/g, "");
        if (!route) return;
        const matchedRepo = state.repos.find((r) => r.id === route || route.startsWith(`${r.id}/`));
        if (matchedRepo && route === matchedRepo.id) {
          openRepoContext(matchedRepo.id);
          return;
        }
        const candidates = [route, `docs/${route}`];
        for (const candidate of candidates) {
          const { data } = await client.callTool("get_node", { node_id: candidate, include_related: false });
          if (data?.found) {
            openNode(candidate);
            return;
          }
        }
        $("knowledgeQuery").value = route.split("/").pop().replace(/[-_]+/g, " ");
        await runKnowledgeSearch();
      });
    });
  }

  async function runKnowledgeSearch() {
    clearError();
    const query = $("knowledgeQuery").value.trim() || "freemocap";
    const args = {
      query,
      include_stubs: $("includeStubsCheck").checked,
      limit: 25,
    };
    if (state.selectedAudience) args.audience = state.selectedAudience;
    const nodeType = $("nodeTypeSelect").value;
    if (nodeType) args.node_type = nodeType;
    const repo = $("repoFilterSelect").value;
    if (repo) args.repo = repo;

    $("knowledgeListStatus").textContent = "Searching…";
    try {
      const { data } = await client.callTool("search_knowledge", args);
      if (!data?.available) {
        $("knowledgeListStatus").textContent = "Knowledge index unavailable";
        $("knowledgeResults").innerHTML = `<p class="muted small" style="padding: 8px;">${escapeHtml(data?.error || "Build knowledge.db first.")}</p>`;
        return;
      }

      const hits = data.hits || [];
      $("knowledgeListStatus").textContent = `${hits.length} result${hits.length === 1 ? "" : "s"} for "${query}"`;

      if (!hits.length) {
        $("knowledgeResults").innerHTML =
          '<p class="muted small" style="padding: 8px;">No matching nodes. Try broadening filters or enabling Stubs.</p>';
        return;
      }

      $("knowledgeResults").innerHTML = hits
        .map(
          (hit) => `
            <button type="button" class="list-item ${hit.id === state.selectedNodeId ? "is-selected" : ""}" data-node-id="${escapeHtml(hit.id)}">
              <span class="list-item-title">${escapeHtml(hit.title)}</span>
              <span class="list-item-meta">
                <span class="badge ${hit.node_type === "concept" || hit.node_type === "architecture" ? "badge-teal" : ""}">${escapeHtml(hit.node_type)}</span>
                ${hit.repo_id ? `<span>${escapeHtml(hit.repo_id)}</span>` : ""}
                ${hit.is_stub ? '<span class="badge badge-warn">stub</span>' : ""}
              </span>
              ${hit.summary ? `<span class="list-item-snippet">${escapeHtml(hit.summary)}</span>` : ""}
            </button>`
        )
        .join("");

      $("knowledgeResults").querySelectorAll("[data-node-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const id = btn.dataset.nodeId;
          if (id.startsWith("repo/")) openRepoContext(id.slice(5));
          else openNode(id);
        });
      });
    } catch (err) {
      $("knowledgeListStatus").textContent = "Search failed";
      showError(`Knowledge search failed: ${err.message}`);
    }
  }

  /* ---- Logs View ---- */

  function levelBadgeClass(level) {
    const upper = String(level || "").toUpperCase();
    if (upper === "ERROR" || upper === "CRITICAL") return "badge-err";
    if (upper === "WARNING") return "badge-warn";
    if (upper === "SUCCESS") return "badge-good";
    if (upper === "API") return "badge-teal";
    return "";
  }

  async function loadLogsView() {
    clearError();
    state.logsLoaded = true;
    try {
      const { data } = await client.callTool("list_logs", { limit: 30 });
      const files = data?.files || [];
      $("logDirStatus").textContent = `${files.length} log file${files.length === 1 ? "" : "s"} · ${data?.log_dir || ""}`;

      if (!files.length) {
        $("logFilesList").innerHTML = '<p class="muted small" style="padding: 8px;">No .log files found yet.</p>';
        $("logEntries").innerHTML = '<p class="muted">No skellylogs files found in the configured log directory.</p>';
        return;
      }

      if (!state.selectedLogFile) state.selectedLogFile = files[0].filename;
      $("logFilesList").innerHTML = files
        .map(
          (f) => `
            <button type="button" class="list-item ${f.filename === state.selectedLogFile ? "is-selected" : ""}" data-log-file="${escapeHtml(f.filename)}">
              <span class="list-item-title mono small">${escapeHtml(f.filename)}</span>
              <span class="list-item-meta">
                ${f.is_active ? '<span class="badge badge-good">active</span>' : ""}
                <span>${escapeHtml(formatBytes(f.size_bytes))}</span>
                <span>${escapeHtml(formatIsoShort(f.modified_utc))}</span>
              </span>
            </button>`
        )
        .join("");

      $("logFilesList").querySelectorAll("[data-log-file]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.selectedLogFile = btn.dataset.logFile;
          $("logFilesList").querySelectorAll(".list-item").forEach((el) => {
            el.classList.toggle("is-selected", el.dataset.logFile === state.selectedLogFile);
          });
          loadSelectedLogEntries();
        });
      });

      await loadSelectedLogEntries();
    } catch (err) {
      showError(`Failed to list logs: ${err.message}`);
    }
  }

  async function loadSelectedLogEntries() {
    clearError();
    const args = {
      tail: Number($("logTailSelect").value) || 100,
    };
    if (state.selectedLogFile) args.filename = state.selectedLogFile;
    const minLevel = $("logLevelSelect").value;
    if (minLevel) args.min_level = minLevel;
    const loggerFilter = $("logLoggerFilter").value.trim();
    if (loggerFilter) args.logger_contains = loggerFilter;
    const queryFilter = $("logQueryFilter").value.trim();
    if (queryFilter) args.query = queryFilter;

    try {
      const { data } = await client.callTool("read_logs", args);
      if (!data?.exists) {
        $("logLevelCounts").innerHTML = "";
        $("logEntries").innerHTML = `<p class="muted">${escapeHtml(data?.error || "Log file not found.")}</p>`;
        return;
      }

      const counts = Object.entries(data.level_counts || {})
        .map(([lvl, cnt]) => `<span class="badge ${levelBadgeClass(lvl)}">${escapeHtml(lvl)} ${cnt}</span>`)
        .join("");
      $("logLevelCounts").innerHTML =
        `<span class="muted">Showing ${data.returned_entries} of ${data.matched_entries} matched (${data.total_entries} total)${data.truncated ? " · truncated" : ""}</span>` +
        counts;

      const entries = data.entries || [];
      if (!entries.length) {
        $("logEntries").innerHTML = '<p class="muted">No log entries match the active filters.</p>';
        return;
      }

      $("logEntries").innerHTML = entries
        .map(
          (entry) => `
            <div class="log-row">
              <span><span class="badge ${levelBadgeClass(entry.level)}">${escapeHtml(entry.level)}</span></span>
              <span class="log-ts">${escapeHtml((entry.timestamp || "—").replace("T", " "))}</span>
              <div class="log-msg">${escapeHtml(entry.message)}${
            entry.source ? `<span class="log-src">${escapeHtml(entry.source)}${entry.delta_t ? ` · ${escapeHtml(entry.delta_t)}` : ""}</span>` : ""
          }</div>
            </div>`
        )
        .join("");
    } catch (err) {
      showError(`Failed to read log file: ${err.message}`);
    }
  }

  async function loadLatestLogSummaryResource() {
    clearError();
    try {
      const { text } = await client.readResource("freemocap://logs/latest");
      $("logLevelCounts").innerHTML = '<span class="badge badge-teal">Resource: freemocap://logs/latest</span>';
      $("logEntries").innerHTML = `<div class="reader-prose" style="padding: 12px 6px;">${renderMarkdown(text)}</div>`;
    } catch (err) {
      showError(`Failed to read freemocap://logs/latest: ${err.message}`);
    }
  }

  /* ---- Recordings View ---- */

  function qualityBadge(quality, status) {
    if (status === "missing") return '<span class="badge">missing</span>';
    if (status === "ambiguous" || status === "invalid") return `<span class="badge badge-err">${escapeHtml(status)}</span>`;
    if (quality === "good") return '<span class="badge badge-good">good</span>';
    if (quality === "acceptable") return '<span class="badge badge-warn">acceptable</span>';
    if (quality === "poor") return '<span class="badge badge-err">poor</span>';
    return '<span class="badge">unknown</span>';
  }

  async function loadRecordingsView() {
    clearError();
    state.recordingsLoaded = true;
    try {
      const { data } = await client.callTool("list_recordings", { limit: 60 });
      const recordings = data?.recordings || [];
      $("recordingsDirStatus").textContent = `${recordings.length} recording${recordings.length === 1 ? "" : "s"} · ${data?.recordings_dir || ""}`;

      if (!recordings.length) {
        $("recordingsList").innerHTML = '<p class="muted small" style="padding: 8px;">No recordings found.</p>';
        $("recordingDetail").innerHTML = '<p class="muted">No recordings found under the configured recordings folder.</p>';
        return;
      }

      if (!state.selectedRecordingId) {
        const preferred = recordings.find((r) => r.recording_id === "freemocap_test_data") || recordings[0];
        state.selectedRecordingId = preferred.recording_id;
      }

      $("recordingsList").innerHTML = recordings
        .map(
          (r) => `
            <button type="button" class="list-item ${r.recording_id === state.selectedRecordingId ? "is-selected" : ""}" data-rec-id="${escapeHtml(r.recording_id)}">
              <span class="list-item-title">${escapeHtml(r.recording_id)}</span>
              <span class="list-item-meta">
                <span>${r.synchronized_video_count} cam${r.synchronized_video_count === 1 ? "" : "s"}</span>
                ${r.has_calibration ? '<span class="badge badge-teal">calib</span>' : ""}
                ${r.has_parquet ? '<span class="badge badge-good">parquet</span>' : ""}
                ${r.has_exports ? '<span class="badge">exports</span>' : ""}
                ${r.has_processing_lock ? '<span class="badge badge-warn">lock</span>' : ""}
              </span>
            </button>`
        )
        .join("");

      $("recordingsList").querySelectorAll("[data-rec-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.selectedRecordingId = btn.dataset.recId;
          $("recordingsList").querySelectorAll(".list-item").forEach((el) => {
            el.classList.toggle("is-selected", el.dataset.recId === state.selectedRecordingId);
          });
          inspectSelectedRecording();
        });
      });

      await inspectSelectedRecording();
    } catch (err) {
      showError(`Failed to list recordings: ${err.message}`);
    }
  }

  async function inspectSelectedRecording() {
    if (!state.selectedRecordingId) return;
    clearError();
    try {
      const { data } = await client.callTool("inspect_recording", { recording_id: state.selectedRecordingId });
      if (!data?.exists) {
        $("recordingDetail").innerHTML = `<p class="muted">${escapeHtml(data?.error || "Recording not found.")}</p>`;
        return;
      }

      const cal = data.calibration || {};
      const reprojStr =
        typeof cal.reprojection_error_px === "number" ? `${cal.reprojection_error_px.toFixed(4)} px` : "—";
      const boardStr = cal.board
        ? `${cal.board.squares_x}×${cal.board.squares_y} (${cal.board.square_length_mm} mm)`
        : "—";

      const warningsHtml =
        data.warnings && data.warnings.length
          ? `<div class="warning-list"><strong>Diagnostics &amp; Warnings (${data.warnings.length})</strong><ul>${data.warnings
              .map((w) => `<li>${escapeHtml(w)}</li>`)
              .join("")}</ul></div>`
          : '<p><span class="badge badge-good">No warnings</span> Recording artifacts look healthy.</p>';

      const camTable =
        cal.cameras && cal.cameras.length
          ? `<h2>Calibrated Cameras (${cal.cameras.length})</h2>
             <table class="data-table">
               <thead><tr><th>Index</th><th>Camera</th><th>Resolution</th><th>Intrinsics</th><th>Extrinsics</th></tr></thead>
               <tbody>
                 ${cal.cameras
                   .map(
                     (c) => `<tr>
                       <td>${c.index ?? "—"}</td>
                       <td class="mono small">${escapeHtml(c.name || c.camera_key)}</td>
                       <td>${Array.isArray(c.size) ? `${c.size[0]}×${c.size[1]}` : "—"}</td>
                       <td>${c.has_intrinsics ? '<span class="badge badge-good">yes</span>' : '<span class="badge badge-err">no</span>'}</td>
                       <td>${c.has_extrinsics ? '<span class="badge badge-good">yes</span>' : '<span class="badge badge-err">no</span>'}</td>
                     </tr>`
                   )
                   .join("")}
               </tbody>
             </table>`
          : "";

      const exportsInfo = data.exports || {};
      const exportsHtml = exportsInfo.present
        ? `<h2>Exports</h2>
           <div class="meta-strip">
             <span class="badge">CSV: ${(exportsInfo.csv_files || []).length}</span>
             <span class="badge">NPY: ${exportsInfo.npy_file_count || 0}</span>
             <span class="badge">NPZ: ${(exportsInfo.npz_files || []).length}</span>
             <span class="badge">3D Models: ${(exportsInfo.model_files || []).length}</span>
             <span class="badge">Retained runs: ${(exportsInfo.retained_run_folders || []).length}</span>
           </div>`
        : "";

      const notesHtml =
        data.layout_notes && data.layout_notes.length
          ? `<h2>Layout Notes</h2><ul>${data.layout_notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>`
          : "";

      $("recordingDetail").innerHTML = `
        <div class="reader-prose">
          <h1>${escapeHtml(data.recording_id)}</h1>
          <div class="meta-strip">
            ${qualityBadge(cal.quality_assessment, cal.status)}
            ${data.recording_uuid ? `<span class="badge mono">${escapeHtml(data.recording_uuid)}</span>` : ""}
            ${data.synchronized_videos_dir ? `<span class="badge">${escapeHtml(data.synchronized_videos_dir)}</span>` : ""}
            ${data.parquet_files.length ? `<span class="badge badge-good">${escapeHtml(data.parquet_files.join(", "))}</span>` : ""}
          </div>
          ${warningsHtml}
          <div class="kv-grid">
            <div class="kv-cell"><div class="kv-cell-label">Synchronized videos</div><div class="kv-cell-value">${data.synchronized_videos.length}</div></div>
            <div class="kv-cell"><div class="kv-cell-label">Reprojection error</div><div class="kv-cell-value">${escapeHtml(reprojStr)}</div></div>
            <div class="kv-cell"><div class="kv-cell-label">ChArUco board</div><div class="kv-cell-value">${escapeHtml(boardStr)}</div></div>
            <div class="kv-cell"><div class="kv-cell-label">Observations used</div><div class="kv-cell-value">${cal.n_observations_used ?? "—"}</div></div>
          </div>
          ${camTable}
          ${exportsHtml}
          ${notesHtml}
        </div>
      `;
    } catch (err) {
      showError(`Failed to inspect recording: ${err.message}`);
    }
  }

  /* ---- Raw MCP Playground ---- */

  function renderPlaygroundSidebar() {
    $("playgroundToolsList").innerHTML = state.tools
      .map(
        (tool) => `
          <button type="button" class="list-item" data-pg-tool="${escapeHtml(tool.name)}">
            <span class="list-item-title mono">${escapeHtml(tool.name)}</span>
            <span class="list-item-snippet">${escapeHtml((tool.description || "").split("\n")[0])}</span>
          </button>`
      )
      .join("");

    const allResources = [
      ...state.resources.map((r) => ({ uri: r.uri, label: r.uri, desc: r.description || "", isTemplate: false })),
      ...state.resourceTemplates.map((t) => ({
        uri: t.uriTemplate,
        label: t.uriTemplate,
        desc: t.description || "",
        isTemplate: true,
      })),
    ];

    $("playgroundResourcesList").innerHTML = allResources
      .map(
        (res) => `
          <button type="button" class="list-item" data-pg-res="${escapeHtml(res.uri)}" data-pg-template="${res.isTemplate ? "1" : "0"}">
            <span class="list-item-title mono small">${escapeHtml(res.label)}</span>
            <span class="list-item-snippet">${escapeHtml(res.desc)}</span>
          </button>`
      )
      .join("");

    $("playgroundToolsList").querySelectorAll("[data-pg-tool]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tool = state.tools.find((t) => t.name === btn.dataset.pgTool);
        if (tool) renderToolRunner(tool);
      });
    });

    $("playgroundResourcesList").querySelectorAll("[data-pg-res]").forEach((btn) => {
      btn.addEventListener("click", () => {
        renderResourceRunner(btn.dataset.pgRes, btn.dataset.pgTemplate === "1");
      });
    });

    const promptsEl = $("playgroundPromptsList");
    if (promptsEl) {
      promptsEl.innerHTML = state.prompts
        .map(
          (p) => `
            <button type="button" class="list-item" data-pg-prompt="${escapeHtml(p.name)}">
              <span class="list-item-title mono">${escapeHtml(p.name)}</span>
              <span class="list-item-snippet">${escapeHtml(p.description || "")}</span>
            </button>`
        )
        .join("");

      promptsEl.querySelectorAll("[data-pg-prompt]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const promptObj = state.prompts.find((p) => p.name === btn.dataset.pgPrompt);
          if (promptObj) renderPromptRunner(promptObj);
        });
      });
    }
  }

  function renderPromptRunner(promptObj) {
    const argsList = Array.isArray(promptObj.arguments) ? promptObj.arguments : [];
    const fieldsHtml = argsList.length
      ? argsList
          .map(
            (arg) => `
              <div class="field-row">
                <label for="pgp_${escapeHtml(arg.name)}">${escapeHtml(arg.name)}${arg.required ? " *" : ""}</label>
                <input id="pgp_${escapeHtml(arg.name)}" name="${escapeHtml(arg.name)}" type="text" placeholder="${escapeHtml(arg.description || "")}" />
              </div>`
          )
          .join("")
      : '<p class="muted small">This prompt takes no arguments.</p>';

    $("playgroundRunner").innerHTML = `
      <div class="reader-prose">
        <h1 class="mono">${escapeHtml(promptObj.name)}</h1>
        <p class="muted">${escapeHtml(promptObj.description || "")}</p>
        <form id="pgPromptForm">
          ${fieldsHtml}
          <button class="btn btn-primary" type="submit">Render Prompt</button>
        </form>
        <div id="pgOutput"></div>
      </div>
    `;

    $("pgPromptForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      clearError();
      const args = {};
      for (const el of e.target.elements) {
        if (el.name && el.value !== "") args[el.name] = el.value;
      }
      $("pgOutput").innerHTML = '<p class="muted" style="margin-top: 14px;">Fetching prompt…</p>';
      try {
        const { result, trace } = await client.getPrompt(promptObj.name, args);
        const text = (result.messages || [])
          .map((m) => `**${m.role || "user"}:**\n\n${m.content?.text || JSON.stringify(m.content)}`)
          .join("\n\n---\n\n");
        $("pgOutput").innerHTML = `
          <h2>Rendered Prompt</h2>
          <div style="margin-bottom: 16px;">${renderMarkdown(text)}</div>
          <div class="wire-grid">
            <div><h3>JSON-RPC Request</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.request, null, 2))}</pre></div>
            <div><h3>JSON-RPC Response</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.response, null, 2))}</pre></div>
          </div>
        `;
      } catch (err) {
        $("pgOutput").innerHTML = "";
        showError(`Prompt render failed: ${err.message}`);
      }
    });
  }

  function renderToolRunner(tool) {
    const schema = tool.inputSchema || {};
    const props = schema.properties || {};
    const required = new Set(schema.required || []);
    const entries = Object.entries(props);

    const fieldsHtml = entries.length
      ? entries
          .map(([key, spec]) => {
            const types = Array.isArray(spec.anyOf)
              ? spec.anyOf.map((a) => a.type).filter(Boolean)
              : [spec.type].filter(Boolean);
            const isBool = types.includes("boolean");
            const isInt = types.includes("integer") || types.includes("number");
            const defVal = spec.default !== undefined && spec.default !== null ? String(spec.default) : "";
            const reqMark = required.has(key) ? " *" : "";

            if (isBool) {
              return `
                <div class="field-row">
                  <label class="checkbox-label">
                    <input type="checkbox" name="${escapeHtml(key)}" data-field-type="boolean" ${spec.default ? "checked" : ""} />
                    <span>${escapeHtml(key)}${reqMark}</span>
                  </label>
                </div>`;
            }
            return `
              <div class="field-row">
                <label for="pg_${escapeHtml(key)}">${escapeHtml(key)}${reqMark} <span class="muted small">(${escapeHtml(types.join(" | ") || "string")})</span></label>
                <input
                  id="pg_${escapeHtml(key)}"
                  name="${escapeHtml(key)}"
                  type="${isInt ? "number" : "text"}"
                  data-field-type="${isInt ? "number" : "string"}"
                  value="${escapeHtml(defVal)}"
                  placeholder="${escapeHtml(spec.description || "")}"
                />
              </div>`;
          })
          .join("")
      : '<p class="muted small">This tool takes no arguments.</p>';

    $("playgroundRunner").innerHTML = `
      <div class="reader-prose">
        <h1 class="mono">${escapeHtml(tool.name)}</h1>
        <p class="muted">${escapeHtml(tool.description || "")}</p>
        <form id="pgToolForm">
          ${fieldsHtml}
          <button class="btn btn-primary" type="submit">Run Tool</button>
        </form>
        <div id="pgOutput"></div>
      </div>
    `;

    $("pgToolForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      clearError();
      const args = {};
      for (const el of e.target.elements) {
        if (!el.name) continue;
        const kind = el.dataset.fieldType;
        if (kind === "boolean") {
          args[el.name] = el.checked;
        } else if (kind === "number") {
          if (el.value !== "") args[el.name] = Number(el.value);
        } else if (el.value !== "") {
          args[el.name] = el.value;
        }
      }
      $("pgOutput").innerHTML = '<p class="muted" style="margin-top: 14px;">Calling MCP tool…</p>';
      try {
        const { data, trace } = await client.callTool(tool.name, args);
        $("pgOutput").innerHTML = `
          <h2>Result</h2>
          <pre class="code-block">${escapeHtml(JSON.stringify(data, null, 2))}</pre>
          <div class="wire-grid">
            <div><h3>JSON-RPC Request</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.request, null, 2))}</pre></div>
            <div><h3>JSON-RPC Response</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.response, null, 2))}</pre></div>
          </div>
        `;
      } catch (err) {
        $("pgOutput").innerHTML = "";
        showError(`Tool call failed: ${err.message}`);
      }
    });
  }

  function renderResourceRunner(uriTemplate, isTemplate) {
    const defaultUri = isTemplate
      ? uriTemplate.replace("{section}", "concepts").replace("{slug}", "calibration").replace("{group}", "start").replace("{node_id}", "concepts%2Fcalibration")
      : uriTemplate;

    $("playgroundRunner").innerHTML = `
      <div class="reader-prose">
        <h1 class="mono">${escapeHtml(uriTemplate)}</h1>
        <form id="pgResForm">
          <div class="field-row">
            <label for="pgResUri">Resource URI</label>
            <input id="pgResUri" type="text" value="${escapeHtml(defaultUri)}" />
          </div>
          <button class="btn btn-primary" type="submit">Read Resource</button>
        </form>
        <div id="pgOutput"></div>
      </div>
    `;

    $("pgResForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      clearError();
      const uri = $("pgResUri").value.trim();
      if (!uri) return;
      $("pgOutput").innerHTML = '<p class="muted" style="margin-top: 14px;">Reading MCP resource…</p>';
      try {
        const { text, trace } = await client.readResource(uri);
        $("pgOutput").innerHTML = `
          <h2>Rendered Content</h2>
          <div style="margin-bottom: 16px;">${renderMarkdown(text)}</div>
          <div class="wire-grid">
            <div><h3>JSON-RPC Request</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.request, null, 2))}</pre></div>
            <div><h3>JSON-RPC Response</h3><pre class="code-block">${escapeHtml(JSON.stringify(trace.response, null, 2))}</pre></div>
          </div>
        `;
      } catch (err) {
        $("pgOutput").innerHTML = "";
        showError(`Resource read failed: ${err.message}`);
      }
    });
  }

  async function openEvidenceExplorer(initialQuery = "") {
    clearError();
    state.selectedNodeId = null;
    $("knowledgeNeighbors").innerHTML =
      '<p class="muted small" style="padding: 8px;">Evidence claims come directly from timestamped primary talks and transcripts via <code>search_evidence</code>. Watch the <strong>Status</strong> badge to distinguish active v2 truth from historical or vibe-check-only claims.</p>';

    $("knowledgeContent").innerHTML = `
      <div class="reader-prose">
        <h1>Primary Evidence &amp; Timestamped Quotes</h1>
        <p class="muted">Drill down beneath canonical Soul syntheses to exact verbatim excerpts with clickable YouTube timestamps and bi-temporal era/epistemic tags.</p>
        <form id="evidenceSearchForm" class="toolbar" style="margin: 14px 0;">
          <input type="search" id="evQuery" value="${escapeHtml(initialQuery)}" placeholder="Search quotes &amp; claims (blank for all)…" aria-label="Search evidence" />
          <select id="evStratum" aria-label="Filter by stratum">
            <option value="">All strata (A–E)</option>
            <option value="A">A · Mission &amp; Org</option>
            <option value="B">B · v2 Engineering</option>
            <option value="C">C · Science &amp; Validation</option>
            <option value="D">D · Workflows &amp; SkellyBot</option>
            <option value="E">E · Historical v0/v1</option>
          </select>
          <select id="evEra" aria-label="Filter by era">
            <option value="">All eras</option>
            <option value="v2-2025-2026">v2 (2025–2026)</option>
            <option value="v1-2023-2025">v1 (2023–2024)</option>
            <option value="v0-2021-2022">v0 (2020–2022)</option>
            <option value="pre-2020-neuroscience">Pre-2020</option>
          </select>
          <select id="evStatus" aria-label="Filter by epistemic status">
            <option value="">All statuses</option>
            <option value="active">active</option>
            <option value="historical">historical</option>
            <option value="superseded">superseded</option>
            <option value="vibe-check-only">vibe-check-only</option>
          </select>
          <select id="evCategory" aria-label="Filter by category">
            <option value="">All categories</option>
            <option value="mission_value">mission_value</option>
            <option value="architectural_invariant">architectural_invariant</option>
            <option value="design_rationale">design_rationale</option>
            <option value="scientific_concept">scientific_concept</option>
            <option value="practical_diagnostic">practical_diagnostic</option>
            <option value="origin_biography">origin_biography</option>
          </select>
          <button class="btn btn-primary btn-sm" type="submit">Search</button>
        </form>
        <div id="evidenceStatus" class="muted small" style="margin-bottom: 10px;"></div>
        <div id="evidenceCards"></div>
      </div>
    `;

    async function runEvSearch() {
      const args = { query: $("evQuery").value.trim(), limit: 50 };
      if ($("evStratum").value) args.stratum = $("evStratum").value;
      if ($("evEra").value) args.era = $("evEra").value;
      if ($("evStatus").value) args.epistemic_status = $("evStatus").value;
      if ($("evCategory").value) args.category = $("evCategory").value;
      $("evidenceStatus").textContent = "Querying search_evidence…";
      try {
        const { data } = await client.callTool("search_evidence", args);
        const hits = data?.hits || [];
        $("evidenceStatus").textContent = `${hits.length} timestamped evidence claim${hits.length === 1 ? "" : "s"}`;
        if (!hits.length) {
          $("evidenceCards").innerHTML = '<p class="muted">No matching evidence claims for these filters.</p>';
          return;
        }
        $("evidenceCards").innerHTML = hits
          .map((h) => {
            const statusClass =
              h.epistemic_status === "active"
                ? "badge-good"
                : h.epistemic_status === "superseded" || h.epistemic_status === "vibe-check-only"
                ? "badge-warn"
                : "";
            return `
              <div class="kv-cell" style="margin-bottom: 12px;">
                <div class="meta-strip" style="margin-bottom: 6px;">
                  <span class="badge">Stratum ${escapeHtml(h.stratum)}</span>
                  <span class="badge ${statusClass}">${escapeHtml(h.epistemic_status)}</span>
                  <span class="badge badge-teal">${escapeHtml(h.category)}</span>
                  <span class="badge">${escapeHtml(h.era)}</span>
                  <span class="badge">${escapeHtml(h.theme)}</span>
                  <a href="${escapeHtml(h.url)}" target="_blank" rel="noopener noreferrer" class="mono small">${escapeHtml(h.video_id)} ${escapeHtml(h.timestamp)}</a>
                </div>
                <p style="margin: 0 0 6px 0;"><strong>${escapeHtml(h.claim)}</strong></p>
                ${h.quote ? `<blockquote style="margin: 4px 0 6px 0;">"${escapeHtml(h.quote)}"</blockquote>` : ""}
                <div class="muted small">${escapeHtml(h.title)}${h.upload_date ? ` · ${escapeHtml(h.upload_date)}` : ""} · <code>${escapeHtml(h.claim_id)}</code></div>
              </div>`;
          })
          .join("");
      } catch (err) {
        $("evidenceStatus").textContent = "Search failed";
        showError(`Evidence search failed: ${err.message}`);
      }
    }

    $("evidenceSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runEvSearch();
    });
    $("evStratum").addEventListener("change", runEvSearch);
    $("evEra").addEventListener("change", runEvSearch);
    $("evStatus").addEventListener("change", runEvSearch);
    $("evCategory").addEventListener("change", runEvSearch);
    await runEvSearch();
  }

  function wireControls() {
    $("dismissErrorBtn").addEventListener("click", clearError);
    $("refreshBtn").addEventListener("click", () => bootstrap());
    $("showMapBtn").addEventListener("click", async () => {
      try {
        const { text } = await client.readResource("freemocap://map");
        renderPolyrepoMapView(text);
      } catch (err) {
        showError(`Failed to load freemocap://map: ${err.message}`);
      }
    });
    $("showEvidenceBtn").addEventListener("click", () => {
      openEvidenceExplorer($("knowledgeQuery").value.trim());
    });

    $("knowledgeSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runKnowledgeSearch();
    });

    $("audienceChips").querySelectorAll("[data-audience]").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.selectedAudience = chip.dataset.audience;
        $("audienceChips").querySelectorAll(".chip").forEach((c) => {
          c.classList.toggle("is-active", c.dataset.audience === state.selectedAudience);
        });
        runKnowledgeSearch();
      });
    });

    $("nodeTypeSelect").addEventListener("change", runKnowledgeSearch);
    $("repoFilterSelect").addEventListener("change", runKnowledgeSearch);
    $("includeStubsCheck").addEventListener("change", runKnowledgeSearch);

    $("applyLogFiltersBtn").addEventListener("click", loadSelectedLogEntries);
    $("logLevelSelect").addEventListener("change", loadSelectedLogEntries);
    $("logTailSelect").addEventListener("change", loadSelectedLogEntries);
    $("loadLatestLogSummaryBtn").addEventListener("click", loadLatestLogSummaryResource);
    $("reloadRecordingsBtn").addEventListener("click", () => {
      state.recordingsLoaded = false;
      loadRecordingsView();
    });
  }

  async function bootstrap() {
    clearError();
    setConnectionState("connecting", "Connecting");
    try {
      await client.ensureInitialized();
      const [tools, resources, templates, prompts, healthRes, mapRes] = await Promise.all([
        client.listTools(),
        client.listResources(),
        client.listResourceTemplates(),
        client.listPrompts().catch(() => []),
        client.callTool("get_server_health", {}),
        client.readResource("freemocap://map"),
      ]);

      state.tools = tools;
      state.resources = resources;
      state.resourceTemplates = templates;
      state.prompts = prompts;
      state.repos = parseReposFromMap(mapRes.text);

      setConnectionState("connected", "Connected");
      renderHealthRibbon(healthRes.data || {}, mapRes.text);
      populateRepoSelect(state.repos);
      renderPlaygroundSidebar();

      if (state.activeView === "knowledge") {
        if (!state.selectedNodeId) renderPolyrepoMapView(mapRes.text);
        await runKnowledgeSearch();
      } else if (state.activeView === "logs") {
        await loadLogsView();
      } else if (state.activeView === "recordings") {
        await loadRecordingsView();
      }
    } catch (err) {
      setConnectionState("error", "Disconnected");
      showError(`Unable to connect to MCP endpoint (${FULL_MCP_URL}): ${err.message}`);
    }
  }

  setupConnectDrawer();
  setupTabs();
  wireControls();
  bootstrap();
})();
