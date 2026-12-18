/* ==========================================================================
   V-SPEC Interactive Requirement Relationship Explorer (2D HiDPI Canvas)
   Inspired by ReactFlow · anvaka/pm · bbycroft/llm
   100% Real Data Only (Zero Synthetic Edges)
   Public API: window.VSPEC_REQ_GRAPH = { mount, unmount }
   ========================================================================== */
(() => {
  "use strict";

  const STYLE_ID = "vspec-req-graph-styles";

  const COLORS = {
    normal: "#0055FF",
    conflict: "#DC2626",
    changed: "#D97706",
    reviewed: "#059669",
    inactive: "#94A3B8",
  };

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function injectStylesOnce() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .vrg-shell {
        display: flex;
        flex-direction: column;
        border: 1px solid var(--border-subtle, #e4e4e7);
        border-radius: 14px;
        background: var(--bg-surface, #ffffff);
        overflow: hidden;
        color: var(--text-primary, #09090b);
        font-family: var(--font-sans, "Pretendard", "Inter", sans-serif);
      }
      .vrg-toolbar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 10px 14px;
        border-bottom: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-subtle, #f4f4f5);
      }
      .vrg-toolbar-group {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px;
      }
      .vrg-select {
        padding: 5px 9px;
        border-radius: 7px;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-surface, #ffffff);
        color: var(--text-primary, #09090b);
        font-size: 12px;
        font-weight: 500;
        outline: none;
      }
      .vrg-pill {
        padding: 4px 10px;
        border-radius: 999px;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-surface, #ffffff);
        color: var(--text-secondary, #52525b);
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.14s ease;
      }
      .vrg-pill:hover {
        border-color: var(--border-strong, #d4d4d8);
        color: var(--text-primary, #09090b);
      }
      .vrg-pill.active {
        background: var(--btn-primary-bg, #09090b);
        color: var(--btn-primary-fg, #ffffff);
        border-color: var(--btn-primary-bg, #09090b);
      }
      .vrg-check {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        font-size: 12px;
        font-weight: 500;
        color: var(--text-secondary, #52525b);
        cursor: pointer;
        padding: 3px 8px;
        border-radius: 7px;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-surface, #ffffff);
      }
      .vrg-zoom-group {
        display: inline-flex;
        align-items: center;
        border: 1px solid var(--border-subtle, #e4e4e7);
        border-radius: 7px;
        background: var(--bg-surface, #ffffff);
        overflow: hidden;
      }
      .vrg-zoom-btn {
        border: none;
        background: transparent;
        color: var(--text-primary, #09090b);
        padding: 4px 9px;
        font-size: 12px;
        font-weight: 600;
        cursor: pointer;
        font-family: var(--font-mono, monospace);
      }
      .vrg-zoom-btn:hover { background: var(--bg-hover, #f0f2f7); }
      .vrg-zoom-pct {
        font-family: var(--font-mono, monospace);
        font-size: 11px;
        padding: 0 7px;
        color: var(--text-secondary, #52525b);
        border-left: 1px solid var(--border-subtle, #e4e4e7);
        border-right: 1px solid var(--border-subtle, #e4e4e7);
      }
      .vrg-legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 6px 14px;
        border-bottom: 1px solid var(--border-subtle, #e4e4e7);
        font-size: 11.5px;
        color: var(--text-secondary, #52525b);
        background: var(--bg-surface, #ffffff);
      }
      .vrg-legend-items {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
      }
      .vrg-legend-item {
        display: inline-flex;
        align-items: center;
        gap: 5px;
      }
      .vrg-dot {
        width: 9px;
        height: 9px;
        border-radius: 50%;
        display: inline-block;
      }
      .vrg-line-sample {
        width: 16px;
        height: 2px;
        display: inline-block;
      }
      .vrg-workspace {
        display: grid;
        grid-template-columns: minmax(0, 1fr) 330px;
        min-height: 520px;
        height: 560px;
      }
      .vrg-canvas-wrap {
        position: relative;
        overflow: hidden;
        background: radial-gradient(circle at 50% 50%, rgba(0, 85, 255, 0.03), transparent 72%);
        cursor: grab;
      }
      .vrg-canvas-wrap.dragging { cursor: grabbing; }
      .vrg-canvas {
        display: block;
        width: 100%;
        height: 100%;
      }
      .vrg-tooltip {
        position: absolute;
        pointer-events: none;
        z-index: 15;
        max-width: 280px;
        padding: 8px 10px;
        border-radius: 8px;
        background: rgba(9, 9, 11, 0.94);
        color: #f8fafc;
        border: 1px solid rgba(148, 163, 184, 0.28);
        font-size: 11.5px;
        line-height: 1.45;
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35);
        opacity: 0;
        transition: opacity 0.1s ease;
      }
      .vrg-tooltip.visible { opacity: 1; }
      .vrg-tooltip-id {
        font-family: var(--font-mono, monospace);
        font-weight: 700;
        color: #93c5fd;
      }
      .vrg-inspector {
        border-left: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-surface, #ffffff);
        padding: 14px 16px;
        overflow-y: auto;
        display: flex;
        flex-direction: column;
        gap: 12px;
      }
      .vrg-ins-empty {
        margin: auto 0;
        text-align: center;
        color: var(--text-muted, #71717a);
        font-size: 12.5px;
        line-height: 1.6;
        padding: 16px;
      }
      .vrg-ins-id {
        font-family: var(--font-mono, monospace);
        font-size: 13.5px;
        font-weight: 700;
        word-break: break-all;
      }
      .vrg-ins-section {
        border-top: 1px solid var(--border-subtle, #e4e4e7);
        padding-top: 10px;
      }
      .vrg-ins-label {
        font-size: 11px;
        font-weight: 700;
        color: var(--text-muted, #71717a);
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 5px;
      }
      .vrg-ins-text {
        font-size: 12.5px;
        line-height: 1.55;
        color: var(--text-secondary, #52525b);
        word-break: break-word;
        max-height: 130px;
        overflow-y: auto;
      }
      .vrg-badge-row {
        display: flex;
        flex-wrap: wrap;
        gap: 5px;
      }
      .vrg-badge {
        display: inline-flex;
        align-items: center;
        padding: 2px 7px;
        border-radius: 999px;
        font-size: 10.5px;
        font-weight: 600;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-subtle, #f4f4f5);
        color: var(--text-secondary, #52525b);
      }
      .vrg-badge.conflict { background: rgba(220,38,38,0.12); color: #dc2626; border-color: rgba(220,38,38,0.35); }
      .vrg-badge.changed { background: rgba(217,119,6,0.12); color: #d97706; border-color: rgba(217,119,6,0.35); }
      .vrg-badge.reviewed { background: rgba(5,150,105,0.12); color: #059669; border-color: rgba(5,150,105,0.35); }
      .vrg-badge.info { background: rgba(0,85,255,0.10); color: #0055ff; border-color: rgba(0,85,255,0.28); }
      .vrg-link-card {
        width: 100%;
        text-align: left;
        padding: 7px 9px;
        border-radius: 7px;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-subtle, #f4f4f5);
        cursor: pointer;
        font-size: 11.5px;
        margin-bottom: 6px;
        color: var(--text-primary, #09090b);
        transition: border-color 0.14s ease;
      }
      .vrg-link-card:hover { border-color: #0055ff; }
      .vrg-actions {
        display: flex;
        flex-direction: column;
        gap: 6px;
        margin-top: 4px;
      }
      .vrg-btn {
        width: 100%;
        padding: 7px 10px;
        border-radius: 7px;
        border: 1px solid var(--border-subtle, #e4e4e7);
        background: var(--bg-surface, #ffffff);
        color: var(--text-primary, #09090b);
        font-size: 12px;
        font-weight: 600;
        cursor: pointer;
        text-align: center;
      }
      .vrg-btn:hover { background: var(--bg-subtle, #f4f4f5); }
      .vrg-btn.primary {
        background: var(--btn-primary-bg, #09090b);
        color: var(--btn-primary-fg, #ffffff);
        border-color: var(--btn-primary-bg, #09090b);
      }
      .vrg-rtm-grid {
        display: grid;
        grid-template-columns: 62px 1fr;
        gap: 4px 8px;
        font-size: 11.5px;
      }
      .vrg-rtm-grid .k { color: var(--text-muted, #71717a); font-weight: 600; }
      .vrg-rtm-grid .v { font-family: var(--font-mono, monospace); word-break: break-all; }

      @media (max-width: 960px) {
        .vrg-workspace {
          grid-template-columns: 1fr;
          height: auto;
        }
        .vrg-canvas-wrap { height: 400px; }
        .vrg-inspector { border-left: none; border-top: 1px solid var(--border-subtle, #e4e4e7); max-height: 360px; }
      }
    `;
    document.head.appendChild(style);
  }

  // ------------------------------------------------------------------------
  // Real-Data-Only Graph Construction (0 Synthetic Edges)
  // ------------------------------------------------------------------------
  function buildGraphModel(dataset, reviewedSet) {
    const nodeMap = new Map();
    const edges = [];

    const ensureNode = (id, patch = {}) => {
      const key = String(id || "").trim();
      if (!key) return null;
      let node = nodeMap.get(key);
      if (!node) {
        node = {
          id: key,
          domain: patch.domain || "Other",
          title: patch.title || key,
          sourceDoc: patch.sourceDoc || "",
          v1Desc: patch.v1Desc || "",
          v2Desc: patch.v2Desc || "",
          desc: patch.desc || "",
          diffStatus: patch.diffStatus || "UNCHANGED",
          changeSummary: patch.changeSummary || "",
          isConflict: false,
          maxSeverity: "",
          conflictIndices: [],
          hasImpact: false,
          impactSummary: "",
          isBaselineSrs: Boolean(patch.isBaselineSrs),
          rtm: null,
          isReviewed: reviewedSet.has(key),
          x: 0,
          y: 0,
          radius: 6,
        };
        nodeMap.set(key, node);
      } else {
        if (patch.domain && node.domain === "Other") node.domain = patch.domain;
        if (patch.title && node.title === node.id) node.title = patch.title;
        if (patch.sourceDoc && !node.sourceDoc) node.sourceDoc = patch.sourceDoc;
        if (patch.v1Desc && !node.v1Desc) node.v1Desc = patch.v1Desc;
        if (patch.v2Desc && !node.v2Desc) node.v2Desc = patch.v2Desc;
        if (patch.desc && !node.desc) node.desc = patch.desc;
        if (patch.diffStatus && node.diffStatus === "UNCHANGED") node.diffStatus = patch.diffStatus;
        if (patch.changeSummary && !node.changeSummary) node.changeSummary = patch.changeSummary;
      }
      return node;
    };

    // 1. Nodes from res_b.diff_items
    const diffItems = dataset?.res_b?.diff_items || [];
    for (const d of diffItems) {
      ensureNode(d.req_id, {
        domain: d.domain || "Other",
        title: d.v2_title || d.v1_title || d.title || d.req_id,
        sourceDoc: d.source_doc || "",
        v1Desc: d.v1_desc || d.v1_excerpt || "",
        v2Desc: d.v2_desc || d.v2_excerpt || "",
        desc: d.v2_desc || d.v1_desc || d.v2_excerpt || d.v1_excerpt || "",
        diffStatus: String(d.status || "UNCHANGED").toUpperCase(),
        changeSummary: d.change_summary || "",
      });
    }

    // 2. Real RTM metadata from res_c.rtm
    const rtmRows = dataset?.res_c?.rtm || [];
    for (const r of rtmRows) {
      const node = ensureNode(r.crs_id, {
        domain: r.domain || "Other",
        title: r.title_ko || r.crs_id,
        sourceDoc: r.crs_source_doc || "",
      });
      if (node) {
        node.rtm = r;
        if (String(r.review_status || "").includes("완료")) {
          node.isReviewed = true;
        }
      }
    }

    // 3. Real Conflict Edges from res_a.conflicts
    const conflicts = dataset?.res_a?.conflicts || [];
    const sevRank = { Critical: 3, Major: 2, Minor: 1 };
    conflicts.forEach((c, idx) => {
      const nA = ensureNode(c.id_a, {
        title: c.title_a || c.id_a,
        sourceDoc: c.doc_a || "",
        desc: c.desc_a || "",
      });
      const nB = ensureNode(c.id_b, {
        title: c.title_b || c.id_b,
        sourceDoc: c.doc_b || "",
        desc: c.desc_b || "",
      });
      if (!nA || !nB || nA.id === nB.id) return;
      const sev = c.severity || "Major";
      [nA, nB].forEach((n) => {
        n.isConflict = true;
        n.conflictIndices.push(idx);
        if ((sevRank[sev] || 0) > (sevRank[n.maxSeverity] || 0)) n.maxSeverity = sev;
      });
      edges.push({
        type: "conflict",
        source: nA.id,
        target: nB.id,
        severity: sev,
        conflictIndex: idx,
        summary: c.summary || "",
      });
    });

    // 4. Real SRS Impact Edges from res_b.srs_impacts
    const impacts = dataset?.res_b?.srs_impacts || [];
    for (const imp of impacts) {
      const src = ensureNode(imp.crs_id, {
        diffStatus: String(imp.diff_status || "MODIFIED").toUpperCase(),
        changeSummary: imp.change_summary || "",
      });
      if (!src) continue;
      src.hasImpact = true;
      src.impactSummary = imp.change_summary || "";
      const srsIds = Array.isArray(imp.impacted_srs_ids) ? imp.impacted_srs_ids : [];
      for (const srsId of srsIds) {
        const tgt = ensureNode(srsId, {
          domain: src.domain,
          title: `기준 SRS 영향 대상 (${imp.action || "Modify"})`,
          sourceDoc: "Baseline SRS",
          desc: imp.change_summary || "",
          diffStatus: "MODIFIED",
          isBaselineSrs: true,
        });
        if (!tgt) continue;
        tgt.hasImpact = true;
        edges.push({
          type: "impact",
          source: src.id,
          target: tgt.id,
          action: imp.action || "Modify",
          summary: imp.change_summary || "",
        });
      }
    }

    // Build adjacency lookup
    const adj = new Map();
    const edgeByNode = new Map();
    for (const n of nodeMap.values()) {
      adj.set(n.id, new Set());
      edgeByNode.set(n.id, []);
    }
    for (const e of edges) {
      adj.get(e.source)?.add(e.target);
      adj.get(e.target)?.add(e.source);
      edgeByNode.get(e.source)?.push(e);
      edgeByNode.get(e.target)?.push(e);
    }

    return {
      nodes: Array.from(nodeMap.values()),
      nodeMap,
      edges,
      adj,
      edgeByNode,
      conflicts,
    };
  }

  // ------------------------------------------------------------------------
  // Zero-Spaghetti Domain Cluster Layout
  // ------------------------------------------------------------------------
  function computeClusterLayout(visibleNodes) {
    const byDomain = new Map();
    for (const n of visibleNodes) {
      const dom = n.domain || "Other";
      if (!byDomain.has(dom)) byDomain.set(dom, []);
      byDomain.get(dom).push(n);
    }

    const domainEntries = Array.from(byDomain.entries()).sort((a, b) => b[1].length - a[1].length);
    const domainCount = domainEntries.length || 1;
    const clusters = [];

    // Spread cluster centers on an airy ellipse
    const baseOrbit = domainCount <= 1 ? 0 : Math.min(340, 185 + visibleNodes.length * 0.42);

    domainEntries.forEach(([dom, list], idx) => {
      const angle = (idx / domainCount) * Math.PI * 2 - Math.PI / 2;
      const cx = Math.cos(angle) * baseOrbit * 1.18;
      const cy = Math.sin(angle) * baseOrbit * 0.88;

      // Place conflict/impact nodes facing inward toward canvas center (0,0) to minimize crossings
      const inwardAngle = Math.atan2(-cy, -cx);
      const priority = [];
      const rest = [];
      for (const n of list) {
        if (n.isConflict || n.hasImpact) priority.push(n);
        else rest.push(n);
      }
      priority.sort((a, b) => a.id.localeCompare(b.id));
      rest.sort((a, b) => a.id.localeCompare(b.id));

      const ordered = [...priority, ...rest];
      let maxR = 46;

      if (ordered.length === 1) {
        ordered[0].x = cx;
        ordered[0].y = cy;
      } else {
        // Place priority nodes on inner arc facing center, rest in concentric rings
        let placed = 0;
        let ring = 0;
        while (placed < ordered.length) {
          const ringRadius = 36 + ring * 30;
          const capacity = Math.max(6, Math.floor((2 * Math.PI * ringRadius) / 24));
          const slice = ordered.slice(placed, placed + capacity);
          const countInRing = slice.length;
          for (let k = 0; k < countInRing; k++) {
            // Start from inwardAngle and alternate +/- so priority nodes hug the inner side
            const step = (Math.PI * 2) / countInRing;
            const offset = k === 0 ? 0 : k % 2 === 1 ? Math.ceil(k / 2) * step : -Math.ceil(k / 2) * step;
            const theta = inwardAngle + offset;
            slice[k].x = cx + Math.cos(theta) * ringRadius;
            slice[k].y = cy + Math.sin(theta) * ringRadius;
          }
          maxR = Math.max(maxR, ringRadius + 24);
          placed += countInRing;
          ring++;
        }
      }

      // Assign node radius by importance
      for (const n of ordered) {
        n.radius = n.isConflict ? 9 : n.hasImpact ? 8 : n.diffStatus !== "UNCHANGED" ? 6.5 : 5;
      }

      clusters.push({ domain: dom, cx, cy, r: maxR, count: list.length });
    });

    return clusters;
  }

  // ------------------------------------------------------------------------
  // Singleton Instance Lifecycle
  // ------------------------------------------------------------------------
  let inst = null;

  function resolveContainer(elOrSel) {
    if (!elOrSel) return null;
    if (typeof elOrSel === "string") return document.querySelector(elOrSel);
    return elOrSel;
  }

  function mount(containerEl, dataset, options = {}) {
    unmount();
    const container = resolveContainer(containerEl);
    if (!container || !dataset) return;

    injectStylesOnce();

    const reviewedSet = new Set(
      options.reviewedIds instanceof Set
        ? Array.from(options.reviewedIds)
        : Array.isArray(options.reviewedIds)
        ? options.reviewedIds
        : []
    );

    const model = buildGraphModel(dataset, reviewedSet);
    const allDomains = Array.from(new Set(model.nodes.map((n) => n.domain))).sort();

    container.innerHTML = `
      <div class="vrg-shell">
        <div class="vrg-toolbar">
          <div class="vrg-toolbar-group">
            <select class="vrg-select" data-vrg-domain aria-label="도메인 필터">
              <option value="ALL">전체 도메인 (${model.nodes.length})</option>
              ${allDomains
                .map((dom) => {
                  const cnt = model.nodes.filter((n) => n.domain === dom).length;
                  return `<option value="${escapeHtml(dom)}">${escapeHtml(dom)} (${cnt})</option>`;
                })
                .join("")}
            </select>
            <button type="button" class="vrg-pill active" data-vrg-status="ALL">전체</button>
            <button type="button" class="vrg-pill" data-vrg-status="CONFLICT">모순 후보</button>
            <button type="button" class="vrg-pill" data-vrg-status="CHANGED">변경</button>
            <button type="button" class="vrg-pill" data-vrg-status="REVIEWED">검수 완료</button>
            <label class="vrg-check">
              <input type="checkbox" data-vrg-include-isolated />
              <span>전체 요구사항(독립 노드 포함)</span>
            </label>
          </div>
          <div class="vrg-toolbar-group">
            <div class="vrg-zoom-group">
              <button type="button" class="vrg-zoom-btn" data-vrg-zoom="out" title="축소">−</button>
              <span class="vrg-zoom-pct" data-vrg-zoom-pct>100%</span>
              <button type="button" class="vrg-zoom-btn" data-vrg-zoom="in" title="확대">+</button>
            </div>
            <button type="button" class="vrg-pill" data-vrg-reset>전체 보기 · 초기화</button>
          </div>
        </div>

        <div class="vrg-legend">
          <div class="vrg-legend-items">
            <span class="vrg-legend-item"><span class="vrg-dot" style="background:${COLORS.conflict}"></span>모순 후보</span>
            <span class="vrg-legend-item"><span class="vrg-dot" style="background:${COLORS.changed}"></span>변경(수정·신규·삭제)</span>
            <span class="vrg-legend-item"><span class="vrg-dot" style="background:${COLORS.reviewed}"></span>검수 완료</span>
            <span class="vrg-legend-item"><span class="vrg-dot" style="background:${COLORS.normal}"></span>일반 요구사항</span>
            <span class="vrg-legend-item"><span class="vrg-line-sample" style="background:${COLORS.conflict}"></span>모순 검출</span>
            <span class="vrg-legend-item"><span class="vrg-line-sample" style="border-top:2px dashed ${COLORS.changed}"></span>SRS 영향</span>
          </div>
          <span data-vrg-stats style="font-family:var(--font-mono,monospace);font-size:11px;"></span>
        </div>

        <div class="vrg-workspace">
          <div class="vrg-canvas-wrap" data-vrg-canvas-wrap>
            <canvas class="vrg-canvas" data-vrg-canvas></canvas>
            <div class="vrg-tooltip" data-vrg-tooltip></div>
          </div>
          <aside class="vrg-inspector" data-vrg-inspector aria-label="선택 요구사항 상세"></aside>
        </div>
      </div>
    `;

    const canvasWrap = container.querySelector("[data-vrg-canvas-wrap]");
    const canvas = container.querySelector("[data-vrg-canvas]");
    const ctx = canvas.getContext("2d");
    const tooltip = container.querySelector("[data-vrg-tooltip]");
    const inspector = container.querySelector("[data-vrg-inspector]");
    const statsEl = container.querySelector("[data-vrg-stats]");
    const zoomPctEl = container.querySelector("[data-vrg-zoom-pct]");

    inst = {
      container,
      dataset,
      options,
      model,
      canvasWrap,
      canvas,
      ctx,
      tooltip,
      inspector,
      statsEl,
      zoomPctEl,
      domainFilter: "ALL",
      statusFilter: options.initialMode === "conflicts" ? "ALL" : "ALL",
      includeIsolated: false,
      visibleNodes: [],
      visibleNodeSet: new Set(),
      visibleEdges: [],
      clusters: [],
      selectedId: options.selectedId || null,
      hoveredId: null,
      cam: { x: 0, y: 0, zoom: 1 },
      width: 640,
      height: 520,
      dragging: false,
      dragMoved: false,
      dragStart: { x: 0, y: 0, camX: 0, camY: 0 },
      listeners: [],
      ro: null,
      mo: null,
    };

    const addListener = (target, evt, fn, opts) => {
      target.addEventListener(evt, fn, opts);
      inst.listeners.push([target, evt, fn, opts]);
    };

    // ResizeObserver for crisp HiDPI canvas
    const syncSize = () => {
      if (!inst) return;
      const rect = canvasWrap.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      inst.width = Math.max(rect.width, 320);
      inst.height = Math.max(rect.height, 360);
      canvas.width = Math.round(inst.width * dpr);
      canvas.height = Math.round(inst.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    };
    if (typeof ResizeObserver !== "undefined") {
      inst.ro = new ResizeObserver(syncSize);
      inst.ro.observe(canvasWrap);
    }

    // Re-render automatically if theme switches
    if (typeof MutationObserver !== "undefined") {
      inst.mo = new MutationObserver(() => draw());
      inst.mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    }

    // Toolbar controls
    addListener(container.querySelector("[data-vrg-domain]"), "change", (e) => {
      inst.domainFilter = e.target.value;
      recomputeAndFit();
    });

    container.querySelectorAll("[data-vrg-status]").forEach((btn) => {
      addListener(btn, "click", () => {
        inst.statusFilter = btn.dataset.vrgStatus;
        container.querySelectorAll("[data-vrg-status]").forEach((b) => b.classList.toggle("active", b === btn));
        recomputeAndFit();
      });
    });

    addListener(container.querySelector("[data-vrg-include-isolated]"), "change", (e) => {
      inst.includeIsolated = e.target.checked;
      recomputeAndFit();
    });

    container.querySelectorAll("[data-vrg-zoom]").forEach((btn) => {
      addListener(btn, "click", () => {
        const factor = btn.dataset.vrgZoom === "in" ? 1.25 : 0.8;
        zoomAt(inst.width / 2, inst.height / 2, factor);
      });
    });

    addListener(container.querySelector("[data-vrg-reset]"), "click", () => {
      inst.selectedId = null;
      fitToView();
      renderInspector();
      draw();
    });

    // Canvas Wheel Zoom (cursor-centered 0.35x ~ 3.2x)
    addListener(
      canvasWrap,
      "wheel",
      (e) => {
        e.preventDefault();
        const rect = canvasWrap.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const factor = e.deltaY < 0 ? 1.14 : 0.88;
        zoomAt(sx, sy, factor);
      },
      { passive: false }
    );

    // Drag Pan & Click / Hover Hit-Test
    addListener(canvasWrap, "pointerdown", (e) => {
      if (e.button !== 0) return;
      inst.dragging = true;
      inst.dragMoved = false;
      inst.dragStart = { x: e.clientX, y: e.clientY, camX: inst.cam.x, camY: inst.cam.y };
      canvasWrap.classList.add("dragging");
      canvasWrap.setPointerCapture?.(e.pointerId);
    });

    addListener(canvasWrap, "pointermove", (e) => {
      const rect = canvasWrap.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;

      if (inst.dragging) {
        const dx = e.clientX - inst.dragStart.x;
        const dy = e.clientY - inst.dragStart.y;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) inst.dragMoved = true;
        inst.cam.x = inst.dragStart.camX + dx;
        inst.cam.y = inst.dragStart.camY + dy;
        hideTooltip();
        draw();
        return;
      }

      const hit = hitTestNode(sx, sy);
      const nextId = hit ? hit.id : null;
      if (nextId !== inst.hoveredId) {
        inst.hoveredId = nextId;
        canvasWrap.style.cursor = hit ? "pointer" : "grab";
        draw();
      }
      if (hit) showTooltip(hit, sx, sy);
      else hideTooltip();
    });

    addListener(canvasWrap, "pointerup", (e) => {
      const wasDrag = inst.dragMoved;
      inst.dragging = false;
      canvasWrap.classList.remove("dragging");
      if (!wasDrag) {
        const rect = canvasWrap.getBoundingClientRect();
        const hit = hitTestNode(e.clientX - rect.left, e.clientY - rect.top);
        inst.selectedId = hit ? hit.id : null;
        renderInspector();
        draw();
      }
    });

    addListener(canvasWrap, "pointerleave", () => {
      inst.dragging = false;
      canvasWrap.classList.remove("dragging");
      inst.hoveredId = null;
      hideTooltip();
      draw();
    });

    syncSize();
    recomputeAndFit();
    renderInspector();
  }

  function recomputeAndFit() {
    if (!inst) return;
    const { model, domainFilter, statusFilter, includeIsolated } = inst;

    inst.visibleNodes = model.nodes.filter((n) => {
      if (domainFilter !== "ALL" && n.domain !== domainFilter) return false;
      const isChanged = n.diffStatus !== "UNCHANGED";
      if (!includeIsolated) {
        const isCore = n.isConflict || n.hasImpact || isChanged || Boolean(n.rtm);
        if (!isCore) return false;
      }
      if (statusFilter === "CONFLICT" && !n.isConflict) return false;
      if (statusFilter === "CHANGED" && !isChanged) return false;
      if (statusFilter === "REVIEWED" && !n.isReviewed) return false;
      return true;
    });

    inst.visibleNodeSet = new Set(inst.visibleNodes.map((n) => n.id));
    inst.visibleEdges = model.edges.filter(
      (e) => inst.visibleNodeSet.has(e.source) && inst.visibleNodeSet.has(e.target)
    );
    inst.clusters = computeClusterLayout(inst.visibleNodes);

    if (inst.selectedId && !inst.visibleNodeSet.has(inst.selectedId)) {
      inst.selectedId = null;
    }

    inst.statsEl.textContent = `노드 ${inst.visibleNodes.length}건 · 실제 연결 ${inst.visibleEdges.length}건`;
    fitToView();
    renderInspector();
    draw();
  }

  function fitToView() {
    if (!inst) return;
    if (!inst.visibleNodes.length) {
      inst.cam = { x: inst.width / 2, y: inst.height / 2, zoom: 1 };
      inst.zoomPctEl.textContent = "100%";
      return;
    }
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of inst.visibleNodes) {
      if (n.x < minX) minX = n.x;
      if (n.x > maxX) maxX = n.x;
      if (n.y < minY) minY = n.y;
      if (n.y > maxY) maxY = n.y;
    }
    const pad = 76;
    const spanX = Math.max(maxX - minX, 140) + pad * 2;
    const spanY = Math.max(maxY - minY, 140) + pad * 2;
    const zoom = Math.max(0.35, Math.min(1.6, Math.min(inst.width / spanX, inst.height / spanY)));
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    inst.cam = {
      zoom,
      x: inst.width / 2 - cx * zoom,
      y: inst.height / 2 - cy * zoom,
    };
    inst.zoomPctEl.textContent = `${Math.round(zoom * 100)}%`;
  }

  function zoomAt(sx, sy, factor) {
    if (!inst) return;
    const prevZoom = inst.cam.zoom;
    const nextZoom = Math.max(0.35, Math.min(3.2, prevZoom * factor));
    const wx = (sx - inst.cam.x) / prevZoom;
    const wy = (sy - inst.cam.y) / prevZoom;
    inst.cam.zoom = nextZoom;
    inst.cam.x = sx - wx * nextZoom;
    inst.cam.y = sy - wy * nextZoom;
    inst.zoomPctEl.textContent = `${Math.round(nextZoom * 100)}%`;
    draw();
  }

  function screenToWorld(sx, sy) {
    return {
      x: (sx - inst.cam.x) / inst.cam.zoom,
      y: (sy - inst.cam.y) / inst.cam.zoom,
    };
  }

  function hitTestNode(sx, sy) {
    if (!inst) return null;
    const pt = screenToWorld(sx, sy);
    const hitPad = 6 / Math.max(inst.cam.zoom, 0.5);
    for (let i = inst.visibleNodes.length - 1; i >= 0; i--) {
      const n = inst.visibleNodes[i];
      const dx = pt.x - n.x;
      const dy = pt.y - n.y;
      const r = n.radius + hitPad;
      if (dx * dx + dy * dy <= r * r) return n;
    }
    return null;
  }

  function showTooltip(node, sx, sy) {
    if (!inst) return;
    const tags = [];
    if (node.isConflict) tags.push(`모순(${node.maxSeverity || "Major"})`);
    if (node.diffStatus !== "UNCHANGED") tags.push(node.diffStatus);
    if (node.isReviewed) tags.push("검수 완료");
    if (!tags.length) tags.push("일반");

    const summary = node.changeSummary || node.title || "";
    inst.tooltip.innerHTML = `
      <div class="vrg-tooltip-id">${escapeHtml(node.id)}</div>
      <div style="font-size:10.5px;color:#cbd5e1;margin:2px 0 4px;">${escapeHtml(node.domain)} · ${escapeHtml(tags.join(" · "))}</div>
      <div style="color:#e2e8f0;">${escapeHtml(summary.slice(0, 90))}${summary.length > 90 ? "…" : ""}</div>
    `;
    const left = Math.min(inst.width - 220, Math.max(10, sx + 14));
    const top = Math.min(inst.height - 90, Math.max(10, sy + 14));
    inst.tooltip.style.left = `${left}px`;
    inst.tooltip.style.top = `${top}px`;
    inst.tooltip.classList.add("visible");
  }

  function hideTooltip() {
    if (inst && inst.tooltip) inst.tooltip.classList.remove("visible");
  }

  function getNodeColors(node) {
    const isChanged = node.diffStatus !== "UNCHANGED";
    let fill = COLORS.normal;
    let ring = null;
    let dot = null;

    if (node.isConflict) {
      fill = COLORS.conflict;
      if (isChanged) ring = COLORS.changed;
      if (node.isReviewed) dot = COLORS.reviewed;
    } else if (isChanged) {
      fill = COLORS.changed;
      if (node.isReviewed) ring = COLORS.reviewed;
    } else if (node.isReviewed) {
      fill = COLORS.reviewed;
    }
    return { fill, ring, dot };
  }

  function draw() {
    if (!inst || !inst.ctx) return;
    const { ctx, width: W, height: H, cam, clusters, visibleNodes, visibleEdges, selectedId, hoveredId, model } = inst;
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";

    ctx.clearRect(0, 0, W, H);
    ctx.save();
    ctx.translate(cam.x, cam.y);
    ctx.scale(cam.zoom, cam.zoom);

    const activeNeighbors = selectedId ? model.adj.get(selectedId) || new Set() : null;

    // 1. Domain Cluster Halos & Labels
    for (const cl of clusters) {
      ctx.beginPath();
      ctx.arc(cl.cx, cl.cy, cl.r, 0, Math.PI * 2);
      ctx.fillStyle = isDark ? "rgba(148, 163, 184, 0.05)" : "rgba(15, 23, 42, 0.025)";
      ctx.fill();
      ctx.strokeStyle = isDark ? "rgba(148, 163, 184, 0.14)" : "rgba(15, 23, 42, 0.08)";
      ctx.lineWidth = 1 / cam.zoom;
      ctx.stroke();

      ctx.font = `700 ${Math.max(10, 12 / Math.sqrt(cam.zoom))}px Pretendard, Inter, sans-serif`;
      ctx.fillStyle = isDark ? "rgba(226, 232, 240, 0.72)" : "rgba(15, 23, 42, 0.68)";
      ctx.textAlign = "center";
      ctx.fillText(`${cl.domain} (${cl.count})`, cl.cx, cl.cy - cl.r - 8 / cam.zoom);
    }

    // 2. Real Edges (Conflict = crimson solid, Impact = amber dashed)
    for (const e of visibleEdges) {
      const a = model.nodeMap.get(e.source);
      const b = model.nodeMap.get(e.target);
      if (!a || !b) continue;

      const touchesSelected = selectedId && (e.source === selectedId || e.target === selectedId);
      const alpha = selectedId ? (touchesSelected ? 0.95 : 0.1) : 0.68;

      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      // Gentle perpendicular curve to prevent straight-line overlap
      const bend = 0.14;
      const cx = mx - dy * bend;
      const cy = my + dx * bend;

      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(cx, cy, b.x, b.y);
      if (e.type === "conflict") {
        ctx.strokeStyle = COLORS.conflict;
        ctx.lineWidth = (e.severity === "Critical" ? 2.5 : 1.6) / Math.sqrt(cam.zoom);
      } else {
        ctx.strokeStyle = COLORS.changed;
        ctx.setLineDash([5 / cam.zoom, 4 / cam.zoom]);
        ctx.lineWidth = 1.8 / Math.sqrt(cam.zoom);
      }
      ctx.stroke();
      ctx.restore();
    }

    // 3. Nodes + Multi-State Rings + Zoom LOD Labels
    for (const n of visibleNodes) {
      const isSel = n.id === selectedId;
      const isHov = n.id === hoveredId;
      const isNeighbor = activeNeighbors ? activeNeighbors.has(n.id) : false;
      const dimmed = Boolean(selectedId && !isSel && !isNeighbor);

      const { fill, ring, dot } = getNodeColors(n);
      const r = isSel || isHov ? n.radius * 1.25 : n.radius;

      ctx.save();
      ctx.globalAlpha = dimmed ? 0.16 : 1;

      // Outer multi-state ring
      if (ring) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, r + 2.8, 0, Math.PI * 2);
        ctx.strokeStyle = ring;
        ctx.lineWidth = 2.1;
        ctx.stroke();
      }

      // Main fill circle
      ctx.beginPath();
      ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
      ctx.fillStyle = dimmed ? COLORS.inactive : fill;
      ctx.fill();

      // Selection halo
      if (isSel || isHov) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, r + 5, 0, Math.PI * 2);
        ctx.strokeStyle = isSel ? "#0055FF" : "rgba(0, 85, 255, 0.55)";
        ctx.lineWidth = 2 / Math.sqrt(cam.zoom);
        ctx.stroke();
      }

      // Mini badge dot (e.g., Reviewed + Conflict)
      if (dot && !dimmed) {
        ctx.beginPath();
        ctx.arc(n.x + r * 0.72, n.y - r * 0.72, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = dot;
        ctx.fill();
        ctx.strokeStyle = isDark ? "#101216" : "#ffffff";
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      // Zoom LOD Labels
      const showLabel =
        isSel ||
        isHov ||
        isNeighbor ||
        (cam.zoom < 0.72 && n.isConflict && n.maxSeverity === "Critical") ||
        (cam.zoom >= 0.72 && cam.zoom < 1.35 && (n.isConflict || n.hasImpact)) ||
        cam.zoom >= 1.35;

      if (showLabel && !dimmed) {
        ctx.font = `${isSel ? "700" : "500"} ${Math.max(8.5, 10.5 / Math.sqrt(cam.zoom))}px "JetBrains Mono", "Pretendard Variable", "Pretendard", "Malgun Gothic", monospace`;
        ctx.fillStyle = isDark ? "#f4f4f5" : "#09090b";
        ctx.textAlign = "center";
        ctx.fillText(n.id, n.x, n.y + r + 11 / Math.sqrt(cam.zoom));

        if (cam.zoom >= 1.45 && n.title && n.title !== n.id) {
          ctx.font = `400 ${Math.max(8, 9.5 / Math.sqrt(cam.zoom))}px Pretendard, sans-serif`;
          ctx.fillStyle = isDark ? "#a1a1aa" : "#52525b";
          const shortTitle = n.title.length > 22 ? n.title.slice(0, 22) + "…" : n.title;
          ctx.fillText(shortTitle, n.x, n.y + r + 22 / Math.sqrt(cam.zoom));
        }
      }
      ctx.restore();
    }

    ctx.restore();
  }

  function renderInspector() {
    if (!inst) return;
    const { inspector, selectedId, model, options } = inst;
    const node = selectedId ? model.nodeMap.get(selectedId) : null;

    if (!node) {
      inspector.innerHTML = `
        <div class="vrg-ins-empty">
          <strong>요구사항 노드를 클릭하세요</strong><br />
          연결된 실제 모순 · 변경 영향 · V-모델 추적표(RTM)와 원문을 즉시 확인할 수 있습니다.<br /><br />
          <span style="font-size:11px;">마우스 휠: 줌 · 드래그: 이동</span>
        </div>`;
      return;
    }

    const nodeEdges = model.edgeByNode.get(node.id) || [];
    const conflictEdges = nodeEdges.filter((e) => e.type === "conflict");
    const descText = node.v2Desc || node.desc || node.v1Desc || "(상세 원문 없음)";

    inspector.innerHTML = `
      <div>
        <div class="vrg-ins-id">${escapeHtml(node.id)}</div>
        <div style="font-size:12px;color:var(--text-secondary,#52525b);margin:3px 0 8px;">${escapeHtml(node.title)}</div>
        <div class="vrg-badge-row">
          <span class="vrg-badge info">${escapeHtml(node.domain)}</span>
          ${node.isConflict ? `<span class="vrg-badge conflict">모순 · ${escapeHtml(node.maxSeverity || "Major")}</span>` : ""}
          ${node.diffStatus !== "UNCHANGED" ? `<span class="vrg-badge changed">${escapeHtml(node.diffStatus)}</span>` : ""}
          ${node.isReviewed ? `<span class="vrg-badge reviewed">검수 완료</span>` : ""}
        </div>
      </div>

      <div class="vrg-ins-section">
        <div class="vrg-ins-label">원문 내용 (${escapeHtml(node.sourceDoc || "문서")})</div>
        <div class="vrg-ins-text">${escapeHtml(descText)}</div>
      </div>

      ${
        conflictEdges.length
          ? `
        <div class="vrg-ins-section">
          <div class="vrg-ins-label">연결된 모순 (${conflictEdges.length}건)</div>
          ${conflictEdges
            .map((e) => {
              const other = e.source === node.id ? e.target : e.source;
              return `
                <button type="button" class="vrg-link-card" data-vrg-jump-conflict="${e.conflictIndex}">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px;">
                    <strong style="font-family:var(--font-mono,monospace);">↔ ${escapeHtml(other)}</strong>
                    <span class="vrg-badge conflict">${escapeHtml(e.severity)}</span>
                  </div>
                  <div style="color:var(--text-secondary,#52525b);">${escapeHtml(e.summary)}</div>
                </button>`;
            })
            .join("")}
        </div>`
          : ""
      }

      ${
        node.rtm
          ? `
        <div class="vrg-ins-section">
          <div class="vrg-ins-label">V-모델 추적표 (RTM)</div>
          <div class="vrg-rtm-grid">
            <span class="k">SyRS</span><span class="v">${escapeHtml(node.rtm.syrs_id || "-")}</span>
            <span class="k">SRS</span><span class="v">${escapeHtml(node.rtm.srs_id || "-")}</span>
            <span class="k">SyRTS</span><span class="v">${escapeHtml(node.rtm.syrts_id || "-")}</span>
            <span class="k">SRTS</span><span class="v">${escapeHtml(Array.isArray(node.rtm.srts_ids) ? node.rtm.srts_ids.join(", ") : node.rtm.srts_ids || "-")}</span>
            <span class="k">상태</span><span class="v">${escapeHtml(node.rtm.review_status || "-")}</span>
          </div>
        </div>`
          : ""
      }

      <div class="vrg-ins-section">
        <div class="vrg-ins-label">상세 화면 바로가기</div>
        <div class="vrg-actions">
          ${
            conflictEdges.length
              ? `<button type="button" class="vrg-btn primary" data-vrg-act-conflict="${conflictEdges[0].conflictIndex}">모순 상세 보기</button>`
              : ""
          }
          <button type="button" class="vrg-btn" data-vrg-act-diff="${escapeHtml(node.id)}">변경 Redline 보기</button>
          ${
            node.rtm
              ? `<button type="button" class="vrg-btn" data-vrg-act-spec="${escapeHtml(node.id)}">사양서 · 추적표 보기</button>`
              : ""
          }
        </div>
      </div>
    `;

    inspector.querySelectorAll("[data-vrg-jump-conflict], [data-vrg-act-conflict]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.vrgJumpConflict ?? btn.dataset.vrgActConflict);
        if (typeof options.onJumpConflict === "function") options.onJumpConflict(idx);
      });
    });
    inspector.querySelector("[data-vrg-act-diff]")?.addEventListener("click", () => {
      if (typeof options.onJumpDiff === "function") options.onJumpDiff(node.id);
    });
    inspector.querySelector("[data-vrg-act-spec]")?.addEventListener("click", () => {
      if (typeof options.onJumpSpec === "function") options.onJumpSpec(node.id, "rtm");
    });
  }

  function unmount() {
    if (!inst) return;
    if (inst.ro) inst.ro.disconnect();
    if (inst.mo) inst.mo.disconnect();
    inst.listeners.forEach(([target, evt, fn, opts]) => target.removeEventListener(evt, fn, opts));
    if (inst.container) inst.container.innerHTML = "";
    inst = null;
  }

  window.VSPEC_REQ_GRAPH = {
    mount,
    unmount,
  };
})();
