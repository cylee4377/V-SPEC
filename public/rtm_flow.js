/* ==========================================================================
   V-SPEC Interactive Requirements Traceability Matrix (RTM) Flow Visualizer
   Public API:
     window.VSPEC_RTM_FLOW = {
       mount(containerEl, dataset, options = {}),
       setSelected(crsId),
       unmount()
     };
   ========================================================================== */
(function () {
  "use strict";

  const STYLE_ID = "vspec-rtm-flow-styles";

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function truncate(text, maxLen) {
    const s = String(text == null ? "" : text).trim();
    if (!s) return "";
    return s.length > maxLen ? s.slice(0, maxLen - 1) + "…" : s;
  }

  function parseSrtsIds(raw) {
    if (Array.isArray(raw)) {
      return raw.map((x) => String(x || "").trim()).filter(Boolean);
    }
    if (typeof raw === "string") {
      return raw
        .split(/[,;\n]+/)
        .map((x) => x.trim())
        .filter(Boolean);
    }
    return [];
  }

  function cleanId(val) {
    const s = String(val == null ? "" : val).trim();
    if (!s || s === "-" || s.toLowerCase() === "n/a" || s.toLowerCase() === "none") {
      return "";
    }
    return s;
  }

  function getStatusMeta(reviewStatus) {
    const s = String(reviewStatus || "").trim();
    if (s.includes("보류")) {
      return { key: "hold", label: "보류", full: s || "보류" };
    }
    if (s.includes("주의")) {
      return { key: "warn", label: "주의", full: s || "주의" };
    }
    if (s.includes("완료") || s.includes("승인") || s.includes("검토")) {
      return { key: "ok", label: "검토 완료", full: s || "검토 완료" };
    }
    return { key: "ok", label: s || "검토 완료", full: s || "검토 완료" };
  }

  function countTraceLinks(row) {
    let count = 0;
    if (cleanId(row.syrs_id)) count += 1;
    if (cleanId(row.srs_id)) count += 1;
    if (cleanId(row.syrts_id)) count += 1;
    count += parseSrtsIds(row.srts_ids).length;
    return count;
  }

  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
.vrf-root {
  --vrf-bg: var(--bg, #ffffff);
  --vrf-bg-soft: var(--bg-soft, #f5f7fa);
  --vrf-surface: var(--surface, #ffffff);
  --vrf-surface-hover: var(--surface-hover, #f8fafc);
  --vrf-text: var(--text, #101114);
  --vrf-text-sub: var(--text-sub, #525866);
  --vrf-text-muted: var(--text-muted, #7c8496);
  --vrf-blue: var(--blue, #0055ff);
  --vrf-blue-tech: var(--blue-tech, #3285ff);
  --vrf-blue-soft: var(--blue-soft, rgba(0, 85, 255, 0.08));
  --vrf-blue-border: var(--blue-border, rgba(0, 85, 255, 0.28));
  --vrf-border: var(--border, #e5e7eb);
  --vrf-border-strong: var(--border-strong, #d1d5db);
  --vrf-crit: var(--critical, #dc2626);
  --vrf-crit-bg: var(--critical-bg, #fef2f2);
  --vrf-crit-bd: var(--critical-border, #fecaca);
  --vrf-warn: var(--warning, #d97706);
  --vrf-warn-bg: var(--warning-bg, #fffbeb);
  --vrf-warn-bd: var(--warning-border, #fde68a);
  --vrf-ok: var(--success, #059669);
  --vrf-ok-bg: var(--success-bg, #ecfdf5);
  --vrf-ok-bd: var(--success-border, #a7f3d0);
  --vrf-node-bg: #ffffff;
  --vrf-node-active-bg: #f3f7ff;
  --vrf-node-empty-bg: #f8fafc;
  --vrf-canvas-bg: linear-gradient(180deg, #fafcff 0%, #ffffff 100%);
  font-family: var(--font-sans, "Pretendard", "Inter", sans-serif);
  color: var(--vrf-text);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

[data-theme="dark"] .vrf-root {
  --vrf-node-bg: #141923;
  --vrf-node-active-bg: #152238;
  --vrf-node-empty-bg: #10141c;
  --vrf-canvas-bg: linear-gradient(180deg, #0d1118 0%, #101520 100%);
}

.vrf-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  background: var(--vrf-surface);
  border: 1px solid var(--vrf-border);
  border-radius: var(--radius-md, 12px);
}

.vrf-toolbar-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.vrf-title {
  font-size: 13.5px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--vrf-text);
}

.vrf-kpi-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  background: var(--vrf-bg-soft);
  color: var(--vrf-text-sub);
  border: 1px solid var(--vrf-border);
}

.vrf-kpi-pill.blue {
  background: var(--vrf-blue-soft);
  color: var(--vrf-blue);
  border-color: var(--vrf-blue-border);
}

.vrf-mode-toggle {
  display: inline-flex;
  padding: 3px;
  background: var(--vrf-bg-soft);
  border: 1px solid var(--vrf-border);
  border-radius: 9px;
  gap: 2px;
}

.vrf-mode-btn {
  border: none;
  background: transparent;
  color: var(--vrf-text-sub);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  padding: 5px 11px;
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
}

.vrf-mode-btn:hover {
  color: var(--vrf-text);
}

.vrf-mode-btn.active {
  background: var(--vrf-surface);
  color: var(--vrf-blue);
  box-shadow: var(--shadow-xs, 0 1px 2px rgba(16, 17, 20, 0.06));
}

.vrf-workspace {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

@media (max-width: 960px) {
  .vrf-workspace {
    grid-template-columns: 1fr;
  }
}

.vrf-sidebar {
  background: var(--vrf-surface);
  border: 1px solid var(--vrf-border);
  border-radius: var(--radius-md, 12px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-height: 680px;
}

.vrf-sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid var(--vrf-border);
  background: var(--vrf-bg-soft);
  font-size: 12px;
  font-weight: 600;
  color: var(--vrf-text-sub);
}

.vrf-kbd-hint {
  font-family: var(--font-mono, monospace);
  font-size: 10.5px;
  color: var(--vrf-text-muted);
  background: var(--vrf-surface);
  border: 1px solid var(--vrf-border);
  border-radius: 5px;
  padding: 1px 6px;
}

.vrf-list {
  overflow-y: auto;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  outline: none;
}

.vrf-list:focus-visible {
  box-shadow: inset 0 0 0 2px var(--vrf-blue-border);
}

.vrf-item {
  width: 100%;
  text-align: left;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 9px;
  padding: 9px 10px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 5px;
  color: var(--vrf-text);
  font-family: inherit;
  transition: background 0.14s ease, border-color 0.14s ease;
}

.vrf-item:hover {
  background: var(--vrf-surface-hover);
  border-color: var(--vrf-border);
}

.vrf-item.active {
  background: var(--vrf-blue-soft);
  border-color: var(--vrf-blue-border);
}

.vrf-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.vrf-crs-id {
  font-family: var(--font-mono, monospace);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--vrf-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.vrf-item.active .vrf-crs-id {
  color: var(--vrf-blue);
}

.vrf-item-badges {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.vrf-badge {
  display: inline-flex;
  align-items: center;
  padding: 1.5px 6px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 700;
  line-height: 1.35;
  border: 1px solid transparent;
  white-space: nowrap;
}

.vrf-badge.hold {
  background: var(--vrf-crit-bg);
  color: var(--vrf-crit);
  border-color: var(--vrf-crit-bd);
}

.vrf-badge.warn {
  background: var(--vrf-warn-bg);
  color: var(--vrf-warn);
  border-color: var(--vrf-warn-bd);
}

.vrf-badge.ok {
  background: var(--vrf-ok-bg);
  color: var(--vrf-ok);
  border-color: var(--vrf-ok-bd);
}

.vrf-badge.edited {
  background: var(--vrf-blue-soft);
  color: var(--vrf-blue);
  border-color: var(--vrf-blue-border);
}

.vrf-badge.neutral {
  background: var(--vrf-bg-soft);
  color: var(--vrf-text-sub);
  border-color: var(--vrf-border);
}

.vrf-item-title {
  font-size: 12px;
  line-height: 1.4;
  color: var(--vrf-text-sub);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.vrf-item-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 10.5px;
  color: var(--vrf-text-muted);
}

.vrf-meta-chips {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.vrf-domain-tag {
  font-weight: 600;
  color: var(--vrf-text-sub);
  background: var(--vrf-bg-soft);
  border: 1px solid var(--vrf-border);
  border-radius: 5px;
  padding: 1px 5px;
}

.vrf-link-count {
  font-family: var(--font-mono, monospace);
  font-size: 10.5px;
  font-weight: 600;
  color: var(--vrf-blue);
}

.vrf-main {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.vrf-diagram-card {
  background: var(--vrf-surface);
  border: 1px solid var(--vrf-border);
  border-radius: var(--radius-md, 12px);
  overflow: hidden;
}

.vrf-col-headers {
  display: grid;
  grid-template-columns: 28% 36% 36%;
  padding: 10px 18px;
  background: var(--vrf-bg-soft);
  border-bottom: 1px solid var(--vrf-border);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--vrf-text-sub);
  letter-spacing: -0.01em;
}

.vrf-col-head {
  display: flex;
  align-items: center;
  gap: 6px;
}

.vrf-col-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--vrf-blue);
  opacity: 0.75;
}

.vrf-col-dot.mid {
  background: var(--vrf-blue-tech);
}

.vrf-col-dot.end {
  background: var(--vrf-ok);
}

.vrf-svg-scroll {
  overflow-x: auto;
  overflow-y: auto;
  max-height: 460px;
  background: var(--vrf-canvas-bg);
  padding: 8px 6px;
}

.vrf-svg {
  display: block;
  width: 100%;
  min-width: 760px;
  height: auto;
}

.vrf-band {
  transition: opacity 0.2s ease;
}

.vrf-band.dimmed {
  opacity: 0.22;
}

.vrf-band.dimmed:hover {
  opacity: 0.56;
}

.vrf-edge-base {
  fill: none;
  stroke: var(--vrf-border-strong);
  stroke-width: 1.5;
  stroke-linecap: round;
}

.vrf-band.active .vrf-edge-base {
  stroke: var(--vrf-blue);
  stroke-width: 2.2;
  opacity: 0.34;
}

.vrf-edge-flow {
  fill: none;
  stroke: var(--vrf-blue-tech);
  stroke-width: 2.3;
  stroke-linecap: round;
  stroke-dasharray: 6 7;
  animation: vrf-flow-dash 1.35s linear infinite;
}

@keyframes vrf-flow-dash {
  from {
    stroke-dashoffset: 26;
  }
  to {
    stroke-dashoffset: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .vrf-edge-flow {
    animation: none;
    stroke-dasharray: none;
    stroke: var(--vrf-blue);
    opacity: 0.9;
  }
}

.vrf-node {
  cursor: pointer;
}

.vrf-node-rect {
  fill: var(--vrf-node-bg);
  stroke: var(--vrf-border-strong);
  stroke-width: 1.25;
  transition: stroke 0.15s ease, fill 0.15s ease, filter 0.15s ease;
}

.vrf-band.active .vrf-node-rect {
  fill: var(--vrf-node-active-bg);
  stroke: var(--vrf-blue-border);
  stroke-width: 1.5;
}

.vrf-node:hover .vrf-node-rect {
  stroke: var(--vrf-blue);
  stroke-width: 1.9;
}

.vrf-node.inspected .vrf-node-rect {
  stroke: var(--vrf-blue);
  stroke-width: 2.3;
  filter: drop-shadow(0 3px 10px rgba(0, 85, 255, 0.20));
}

.vrf-node.placeholder .vrf-node-rect {
  fill: var(--vrf-node-empty-bg);
  stroke: var(--vrf-border-strong);
  stroke-width: 1.25;
  stroke-dasharray: 5 4;
}

.vrf-node-tier {
  font-family: var(--font-mono, monospace);
  font-size: 9.5px;
  font-weight: 700;
  fill: var(--vrf-blue);
}

.vrf-node.placeholder .vrf-node-tier {
  fill: var(--vrf-text-muted);
}

.vrf-node-id {
  font-family: var(--font-mono, monospace);
  font-size: 11px;
  font-weight: 700;
  fill: var(--vrf-text);
}

.vrf-node.placeholder .vrf-node-id {
  font-family: var(--font-sans, sans-serif);
  font-size: 10.5px;
  font-weight: 600;
  fill: var(--vrf-text-muted);
}

.vrf-node-sub {
  font-family: var(--font-sans, sans-serif);
  font-size: 10.5px;
  fill: var(--vrf-text-sub);
}

.vrf-node-dot {
  fill: var(--vrf-blue);
}

.vrf-node-dot.hold {
  fill: var(--vrf-crit);
}

.vrf-node-dot.warn {
  fill: var(--vrf-warn);
}

.vrf-node-dot.ok {
  fill: var(--vrf-ok);
}

.vrf-inspector {
  background: var(--vrf-surface);
  border: 1px solid var(--vrf-border);
  border-radius: var(--radius-md, 12px);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.vrf-insp-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--vrf-border);
}

.vrf-insp-id-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.vrf-tier-pill {
  font-family: var(--font-mono, monospace);
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--vrf-blue);
  color: #ffffff;
}

.vrf-insp-id {
  font-family: var(--font-mono, monospace);
  font-size: 14px;
  font-weight: 700;
  color: var(--vrf-text);
}

.vrf-insp-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--vrf-text);
  margin-top: 4px;
}

.vrf-jump-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--vrf-blue-border);
  background: var(--vrf-blue-soft);
  color: var(--vrf-blue);
  font-family: inherit;
  font-size: 12px;
  font-weight: 700;
  padding: 7px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.vrf-jump-btn:hover {
  background: var(--vrf-blue);
  color: #ffffff;
  border-color: var(--vrf-blue);
}

.vrf-insp-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
}

@media (max-width: 720px) {
  .vrf-insp-grid {
    grid-template-columns: 1fr;
  }
}

.vrf-field {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.vrf-field.full {
  grid-column: 1 / -1;
}

.vrf-field-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--vrf-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.02em;
}

.vrf-field-val {
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--vrf-text);
  white-space: pre-wrap;
  word-break: break-word;
}

.vrf-link-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 2px;
}

.vrf-link-chip {
  font-family: var(--font-mono, monospace);
  font-size: 11px;
  font-weight: 600;
  padding: 3px 8px;
  border-radius: 6px;
  border: 1px solid var(--vrf-blue-border);
  background: var(--vrf-blue-soft);
  color: var(--vrf-blue);
  cursor: pointer;
}

.vrf-link-chip:hover {
  background: var(--vrf-blue);
  color: #ffffff;
}

.vrf-empty {
  padding: 36px 20px;
  text-align: center;
  background: var(--vrf-surface);
  border: 1px dashed var(--vrf-border-strong);
  border-radius: var(--radius-md, 12px);
  color: var(--vrf-text-sub);
  font-size: 13px;
}
`;
    document.head.appendChild(style);
  }

  let state = null;

  function buildIndex(dataset) {
    const resC = (dataset && dataset.res_c) || {};
    const resA = (dataset && dataset.res_a) || {};
    const syrsById = new Map();
    const srsById = new Map();
    const syrtsById = new Map();
    const srtsById = new Map();

    (resC.syrs || []).forEach((item) => {
      if (item && item.req_id) syrsById.set(String(item.req_id).trim(), item);
    });
    (resC.srs || []).forEach((item) => {
      if (item && item.req_id) srsById.set(String(item.req_id).trim(), item);
    });
    (resC.syrts || []).forEach((item) => {
      if (item && item.test_id) syrtsById.set(String(item.test_id).trim(), item);
    });
    (resC.srts || []).forEach((item) => {
      if (item && item.test_id) srtsById.set(String(item.test_id).trim(), item);
    });

    const conflictsByCrs = new Map();
    (resA.conflicts || []).forEach((c) => {
      if (!c) return;
      [c.id_a, c.id_b].forEach((id) => {
        const key = cleanId(id);
        if (!key) return;
        if (!conflictsByCrs.has(key)) conflictsByCrs.set(key, []);
        conflictsByCrs.get(key).push(c);
      });
    });

    const rtm = Array.isArray(resC.rtm) ? resC.rtm : [];
    const rtmByCrs = new Map();
    rtm.forEach((row) => {
      if (row && row.crs_id) rtmByCrs.set(String(row.crs_id).trim(), row);
    });

    return {
      rtm,
      rtmByCrs,
      syrsById,
      srsById,
      syrtsById,
      srtsById,
      conflictsByCrs,
    };
  }

  function filterRtmRows(rtm, opts) {
    const targetSet = opts.targetCrsIds;
    const query = (opts.searchQuery || "").toLowerCase();
    const flaggedOnly = Boolean(opts.flaggedOnly);

    return rtm.filter((row) => {
      if (!row || !row.crs_id) return false;
      if (targetSet && !targetSet.has(row.crs_id)) return false;
      if (flaggedOnly) {
        const st = String(row.review_status || "");
        if (!st.includes("보류") && !st.includes("주의")) return false;
      }
      if (query) {
        const hay = [
          row.crs_id,
          row.title_ko,
          row.domain,
          row.syrs_id,
          row.srs_id,
          row.syrts_id,
          Array.isArray(row.srts_ids) ? row.srts_ids.join(" ") : row.srts_ids,
          row.asil,
          row.review_status,
          row.crs_source_doc,
        ]
          .map((x) => String(x || "").toLowerCase())
          .join(" ");
        if (!hay.includes(query)) return false;
      }
      return true;
    });
  }

  function getVisibleDiagramRows(st) {
    const rows = st.filteredRtm;
    if (!rows.length) return [];
    if (st.viewMode === "all") {
      return rows;
    }
    const idx = rows.findIndex((r) => r.crs_id === st.selectedCrsId);
    const center = idx >= 0 ? idx : 0;
    const windowSize = 5;
    let start = Math.max(0, center - 2);
    let end = Math.min(rows.length, start + windowSize);
    if (end - start < windowSize) {
      start = Math.max(0, end - windowSize);
    }
    return rows.slice(start, end);
  }

  function cubicPath(x1, y1, x2, y2) {
    const dx = Math.max(36, (x2 - x1) * 0.48);
    return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
  }

  function renderNodeSvg(cfg) {
    const {
      x,
      y,
      w,
      h,
      tierLabel,
      nodeType,
      nodeId,
      crsId,
      subText,
      statusKey,
      placeholder,
      inspected,
    } = cfg;

    const classes = ["vrf-node"];
    if (placeholder) classes.push("placeholder");
    if (inspected) classes.push("inspected");

    const safeTier = escapeHtml(tierLabel);
    const safeId = escapeHtml(placeholder ? "미연결 / 추적 관계 없음" : truncate(nodeId, 26));
    const safeSub = escapeHtml(truncate(subText, 24));
    const dotClass = statusKey ? `vrf-node-dot ${escapeHtml(statusKey)}` : "vrf-node-dot";

    return `<g class="${classes.join(" ")}" data-node-type="${escapeHtml(nodeType)}" data-node-id="${escapeHtml(nodeId || "")}" data-crs-id="${escapeHtml(crsId)}" data-placeholder="${placeholder ? "1" : "0"}" role="button" tabindex="0" aria-label="${safeTier} ${safeId}">
      <rect class="vrf-node-rect" x="${x}" y="${y}" width="${w}" height="${h}" rx="9" ry="9" />
      ${placeholder ? "" : `<circle class="${dotClass}" cx="${x + w - 12}" cy="${y + 13}" r="3.5" />`}
      <text class="vrf-node-tier" x="${x + 11}" y="${y + 16}">${safeTier}</text>
      <text class="vrf-node-id" x="${x + 11}" y="${y + 32}">${safeId}</text>
      ${subText ? `<text class="vrf-node-sub" x="${x + 11}" y="${y + 47}">${safeSub}</text>` : ""}
    </g>`;
  }

  function renderEdgeSvg(d, isActive) {
    if (isActive) {
      return `<path class="vrf-edge-base" d="${d}" /><path class="vrf-edge-flow" d="${d}" />`;
    }
    return `<path class="vrf-edge-base" d="${d}" />`;
  }

  function renderDiagramSvg(st) {
    const rows = getVisibleDiagramRows(st);
    if (!rows.length) {
      return `<div class="vrf-empty">현재 필터 조건에 해당하는 요구사항 추적 데이터가 없습니다.</div>`;
    }

    const col0X = 18;
    const col0W = 226;
    const col1X = 336;
    const col1W = 236;
    const col2X = 666;
    const col2W = 236;
    const nodeH = 56;
    const srtsNodeH = 44;
    const srtsGap = 8;
    const branchGap = 16;
    const bandPadY = 16;
    const bandGap = 14;

    let cursorY = 14;
    const bandChunks = [];

    rows.forEach((row) => {
      const crsId = String(row.crs_id);
      const isSelected = crsId === st.selectedCrsId;
      const statusMeta = getStatusMeta(row.review_status);

      const syrsId = cleanId(row.syrs_id);
      const srsId = cleanId(row.srs_id);
      const syrtsId = cleanId(row.syrts_id);
      const srtsIds = parseSrtsIds(row.srts_ids);

      const srtsSlots = Math.max(1, srtsIds.length);
      const srtsTotalH = srtsSlots * srtsNodeH + (srtsSlots - 1) * srtsGap;
      const topBranchH = nodeH;
      const botBranchH = Math.max(nodeH, srtsTotalH);
      const innerH = topBranchH + branchGap + botBranchH;
      const bandH = innerH + bandPadY * 2;
      const bandTop = cursorY;

      const topY = bandTop + bandPadY;
      const botTopY = topY + topBranchH + branchGap;
      const srsY = botTopY + (botBranchH - nodeH) / 2;
      const crsY = bandTop + (bandH - nodeH) / 2;

      const syrsObj = syrsId ? st.index.syrsById.get(syrsId) : null;
      const srsObj = srsId ? st.index.srsById.get(srsId) : null;
      const syrtsObj = syrtsId ? st.index.syrtsById.get(syrtsId) : null;

      const edges = [];
      const crsRightX = col0X + col0W;
      const crsMidY = crsY + nodeH / 2;
      const syrsMidY = topY + nodeH / 2;
      const srsMidY = srsY + nodeH / 2;

      // Only draw edges for real existing links — never fabricate lines to missing nodes
      if (syrsId) {
        edges.push(renderEdgeSvg(cubicPath(crsRightX, crsMidY, col1X, syrsMidY), isSelected));
      }
      if (srsId) {
        edges.push(renderEdgeSvg(cubicPath(crsRightX, crsMidY, col1X, srsMidY), isSelected));
      }
      if (syrsId && syrtsId) {
        edges.push(renderEdgeSvg(cubicPath(col1X + col1W, syrsMidY, col2X, syrsMidY), isSelected));
      }

      const nodes = [];
      const selNode = st.selectedNode || {};

      // Col 0: CRS
      nodes.push(
        renderNodeSvg({
          x: col0X,
          y: crsY,
          w: col0W,
          h: nodeH,
          tierLabel: `CRS · ${row.domain || "REQ"}`,
          nodeType: "crs",
          nodeId: crsId,
          crsId,
          subText: row.title_ko || "",
          statusKey: statusMeta.key,
          placeholder: false,
          inspected: isSelected && selNode.type === "crs" && selNode.id === crsId,
        })
      );

      // Col 1 Top: SyRS
      nodes.push(
        renderNodeSvg({
          x: col1X,
          y: topY,
          w: col1W,
          h: nodeH,
          tierLabel: "SyRS · 시스템 요구사항",
          nodeType: "syrs",
          nodeId: syrsId,
          crsId,
          subText: syrsObj ? syrsObj.title : "",
          statusKey: syrsObj ? getStatusMeta(syrsObj.review_status).key : "",
          placeholder: !syrsId,
          inspected: isSelected && selNode.type === "syrs" && selNode.id === syrsId,
        })
      );

      // Col 1 Bottom: SRS
      nodes.push(
        renderNodeSvg({
          x: col1X,
          y: srsY,
          w: col1W,
          h: nodeH,
          tierLabel: "SRS · SW 요구사항",
          nodeType: "srs",
          nodeId: srsId,
          crsId,
          subText: srsObj ? srsObj.title : "",
          statusKey: srsObj ? getStatusMeta(srsObj.review_status).key : "",
          placeholder: !srsId,
          inspected: isSelected && selNode.type === "srs" && selNode.id === srsId,
        })
      );

      // Col 2 Top: SyRTS
      nodes.push(
        renderNodeSvg({
          x: col2X,
          y: topY,
          w: col2W,
          h: nodeH,
          tierLabel: "SyRTS · 시스템 시험",
          nodeType: "syrts",
          nodeId: syrtsId,
          crsId,
          subText: syrtsObj ? syrtsObj.test_type || syrtsObj.title : "",
          statusKey: syrtsObj ? getStatusMeta(syrtsObj.review_status).key : "",
          placeholder: !syrtsId,
          inspected: isSelected && selNode.type === "syrts" && selNode.id === syrtsId,
        })
      );

      // Col 2 Bottom: SRTS (1:N fan-out or single placeholder)
      if (!srtsIds.length) {
        nodes.push(
          renderNodeSvg({
            x: col2X,
            y: srsY,
            w: col2W,
            h: nodeH,
            tierLabel: "SRTS · SW 시험",
            nodeType: "srts",
            nodeId: "",
            crsId,
            subText: "",
            statusKey: "",
            placeholder: true,
            inspected: isSelected && selNode.type === "srts" && !selNode.id,
          })
        );
      } else {
        srtsIds.forEach((tid, idx) => {
          const itemY = botTopY + idx * (srtsNodeH + srtsGap);
          const itemMidY = itemY + srtsNodeH / 2;
          const srtsObj = st.index.srtsById.get(tid);

          if (srsId) {
            edges.push(renderEdgeSvg(cubicPath(col1X + col1W, srsMidY, col2X, itemMidY), isSelected));
          }

          nodes.push(
            renderNodeSvg({
              x: col2X,
              y: itemY,
              w: col2W,
              h: srtsNodeH,
              tierLabel: srtsObj && srtsObj.test_type ? `SRTS · ${truncate(srtsObj.test_type, 16)}` : "SRTS · SW 시험",
              nodeType: "srts",
              nodeId: tid,
              crsId,
              subText: "",
              statusKey: srtsObj ? getStatusMeta(srtsObj.review_status).key : "",
              placeholder: false,
              inspected: isSelected && selNode.type === "srts" && selNode.id === tid,
            })
          );
        });
      }

      const bandBg = isSelected
        ? `<rect x="8" y="${bandTop}" width="904" height="${bandH}" rx="12" ry="12" fill="var(--vrf-blue-soft)" stroke="var(--vrf-blue-border)" stroke-width="1" />`
        : `<rect x="8" y="${bandTop}" width="904" height="${bandH}" rx="12" ry="12" fill="transparent" stroke="var(--vrf-border)" stroke-width="0.75" stroke-dasharray="3 4" />`;

      bandChunks.push(
        `<g class="vrf-band ${isSelected ? "active" : "dimmed"}" data-band-crs="${escapeHtml(crsId)}">${bandBg}${edges.join("")}${nodes.join("")}</g>`
      );

      cursorY += bandH + bandGap;
    });

    const totalH = Math.max(220, cursorY + 4);
    return `<svg class="vrf-svg" viewBox="0 0 920 ${totalH}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="요구사항 추적 관계 다이어그램">${bandChunks.join("")}</svg>`;
  }

  function renderInspectorHtml(st) {
    if (!st.selectedCrsId || !st.selectedNode) {
      return `<div class="vrf-inspector"><div class="vrf-field-val" style="color:var(--vrf-text-muted);">좌측 목록 또는 다이어그램에서 노드를 선택하면 상세 사양과 추적 정보를 확인할 수 있습니다.</div></div>`;
    }

    const { type, id, crsId, placeholder } = st.selectedNode;
    const rtmRow = st.index.rtmByCrs.get(crsId);
    const isEdited = st.options.editedCrsIds.has(crsId);
    const tierNames = {
      crs: "CRS",
      syrs: "SyRS",
      srs: "SRS",
      syrts: "SyRTS",
      srts: "SRTS",
    };
    const tierLabel = tierNames[type] || "REQ";

    if (placeholder || (!id && type !== "crs")) {
      return `
        <div class="vrf-inspector">
          <div class="vrf-insp-head">
            <div>
              <div class="vrf-insp-id-row">
                <span class="vrf-tier-pill">${escapeHtml(tierLabel)}</span>
                <span class="vrf-insp-id">미연결 / 추적 관계 없음</span>
              </div>
              <div class="vrf-insp-title">${escapeHtml(crsId)}에 연결된 ${escapeHtml(tierLabel)} 항목이 실제 추적표에 없습니다.</div>
            </div>
          </div>
          <div class="vrf-field-val" style="color:var(--vrf-text-sub);">가짜 링크를 생성하지 않고 비어 있는 추적 슬롯을 그대로 표시합니다.</div>
        </div>
      `;
    }

    let detail = null;
    if (type === "syrs") detail = st.index.syrsById.get(id) || null;
    else if (type === "srs") detail = st.index.srsById.get(id) || null;
    else if (type === "syrts") detail = st.index.syrtsById.get(id) || null;
    else if (type === "srts") detail = st.index.srtsById.get(id) || null;

    const statusRaw = (detail && detail.review_status) || (rtmRow && rtmRow.review_status) || "";
    const statusMeta = getStatusMeta(statusRaw);
    const asil = (detail && detail.asil) || (rtmRow && rtmRow.asil) || "";
    const title =
      (detail && detail.title) ||
      (rtmRow && rtmRow.title_ko) ||
      id;

    let jumpBtnHtml = "";
    if (type === "syrs" || type === "srs" || type === "syrts" || type === "srts") {
      jumpBtnHtml = `<button type="button" class="vrf-jump-btn" data-jump-tab="${escapeHtml(type)}" data-jump-crs="${escapeHtml(crsId)}">${escapeHtml(tierLabel)} 시트에서 편집하기 →</button>`;
    } else if (type === "crs" && rtmRow) {
      const firstTab = cleanId(rtmRow.syrs_id)
        ? "syrs"
        : cleanId(rtmRow.srs_id)
          ? "srs"
          : cleanId(rtmRow.syrts_id)
            ? "syrts"
            : parseSrtsIds(rtmRow.srts_ids).length
              ? "srts"
              : "";
      if (firstTab) {
        jumpBtnHtml = `<button type="button" class="vrf-jump-btn" data-jump-tab="${escapeHtml(firstTab)}" data-jump-crs="${escapeHtml(crsId)}">${escapeHtml(tierNames[firstTab])} 시트에서 편집하기 →</button>`;
      }
    }

    const fields = [];

    if (type === "crs" && rtmRow) {
      fields.push({ label: "도메인", value: rtmRow.domain || "-" });
      fields.push({ label: "출처 문서", value: rtmRow.crs_source_doc || "-" });
      fields.push({ label: "검토 상태", value: statusMeta.full });
      fields.push({ label: "추적 링크 수", value: `${countTraceLinks(rtmRow)}개 연결됨` });

      const linkedChips = [];
      const syrsId = cleanId(rtmRow.syrs_id);
      const srsId = cleanId(rtmRow.srs_id);
      const syrtsId = cleanId(rtmRow.syrts_id);
      const srtsIds = parseSrtsIds(rtmRow.srts_ids);
      if (syrsId) linkedChips.push({ type: "syrs", id: syrsId });
      if (srsId) linkedChips.push({ type: "srs", id: srsId });
      if (syrtsId) linkedChips.push({ type: "syrts", id: syrtsId });
      srtsIds.forEach((tid) => linkedChips.push({ type: "srts", id: tid }));

      const conflicts = st.index.conflictsByCrs.get(crsId) || [];
      if (conflicts.length) {
        const summaries = conflicts
          .slice(0, 2)
          .map((c) => `[${c.severity || "Conflict"}] ${c.summary || c.conflict_type || ""}`)
          .join("\n");
        fields.push({ label: `연관 모순 (${conflicts.length}건)`, value: summaries, full: true });
      }

      const chipsHtml = linkedChips.length
        ? `<div class="vrf-field full">
            <span class="vrf-field-label">연결된 하위 사양 · 시험 노드</span>
            <div class="vrf-link-chips">
              ${linkedChips
                .map(
                  (ch) =>
                    `<button type="button" class="vrf-link-chip" data-insp-type="${escapeHtml(ch.type)}" data-insp-id="${escapeHtml(ch.id)}" data-insp-crs="${escapeHtml(crsId)}">${escapeHtml(ch.id)}</button>`
                )
                .join("")}
            </div>
          </div>`
        : "";

      return `
        <div class="vrf-inspector">
          <div class="vrf-insp-head">
            <div>
              <div class="vrf-insp-id-row">
                <span class="vrf-tier-pill">${escapeHtml(tierLabel)}</span>
                <span class="vrf-insp-id">${escapeHtml(id)}</span>
                ${asil ? `<span class="vrf-badge neutral">${escapeHtml(asil)}</span>` : ""}
                <span class="vrf-badge ${escapeHtml(statusMeta.key)}">${escapeHtml(statusMeta.label)}</span>
                ${isEdited ? `<span class="vrf-badge edited">수정됨</span>` : ""}
              </div>
              <div class="vrf-insp-title">${escapeHtml(title)}</div>
            </div>
            ${jumpBtnHtml}
          </div>
          <div class="vrf-insp-grid">
            ${fields
              .map(
                (f) => `<div class="vrf-field${f.full ? " full" : ""}">
                  <span class="vrf-field-label">${escapeHtml(f.label)}</span>
                  <div class="vrf-field-val">${escapeHtml(f.value)}</div>
                </div>`
              )
              .join("")}
            ${chipsHtml}
          </div>
        </div>
      `;
    }

    if ((type === "syrs" || type === "srs") && detail) {
      fields.push({ label: "설명 / 요구사항 명세", value: detail.description || "-", full: true });
      fields.push({ label: "구현 기준 · 파라미터", value: detail.parameters || "-" });
      fields.push({ label: "검증 방법", value: detail.verification || "-" });
      fields.push({ label: "상위 CRS / 출처", value: `${detail.parent_crs_id || crsId} · ${detail.source_doc || "-"}` });
      fields.push({ label: "검토 상태", value: statusMeta.full });
    } else if ((type === "syrts" || type === "srts") && detail) {
      fields.push({ label: "시험 유형", value: detail.test_type || "-" });
      fields.push({ label: "대상 요구사항", value: detail.target_req_id || "-" });
      fields.push({ label: "사전 조건 (Precondition)", value: detail.precondition || "-", full: true });
      fields.push({ label: "입력 조건 (Input)", value: detail.input_condition || "-" });
      fields.push({ label: "합격 기준 (Expected Result)", value: detail.expected_result || "-" });
    } else {
      fields.push({
        label: "상세 데이터",
        value: `해당 ID(${id})의 상세 레코드가 현재 데이터셋에 없습니다.`,
        full: true,
      });
    }

    return `
      <div class="vrf-inspector">
        <div class="vrf-insp-head">
          <div>
            <div class="vrf-insp-id-row">
              <span class="vrf-tier-pill">${escapeHtml(tierLabel)}</span>
              <span class="vrf-insp-id">${escapeHtml(id)}</span>
              ${asil ? `<span class="vrf-badge neutral">${escapeHtml(asil)}</span>` : ""}
              <span class="vrf-badge ${escapeHtml(statusMeta.key)}">${escapeHtml(statusMeta.label)}</span>
              ${isEdited ? `<span class="vrf-badge edited">수정됨</span>` : ""}
            </div>
            <div class="vrf-insp-title">${escapeHtml(title)}</div>
          </div>
          ${jumpBtnHtml}
        </div>
        <div class="vrf-insp-grid">
          ${fields
            .map(
              (f) => `<div class="vrf-field${f.full ? " full" : ""}">
                <span class="vrf-field-label">${escapeHtml(f.label)}</span>
                <div class="vrf-field-val">${escapeHtml(f.value)}</div>
              </div>`
            )
            .join("")}
        </div>
      </div>
    `;
  }

  function renderListHtml(st) {
    if (!st.filteredRtm.length) {
      return `<div style="padding:20px 12px; text-align:center; font-size:12px; color:var(--vrf-text-muted);">표시할 CRS 항목이 없습니다.</div>`;
    }

    return st.filteredRtm
      .map((row) => {
        const crsId = String(row.crs_id);
        const isActive = crsId === st.selectedCrsId;
        const statusMeta = getStatusMeta(row.review_status);
        const isEdited = st.options.editedCrsIds.has(crsId);
        const links = countTraceLinks(row);

        return `<button type="button" class="vrf-item${isActive ? " active" : ""}" role="option" aria-selected="${isActive ? "true" : "false"}" data-crs-id="${escapeHtml(crsId)}">
          <div class="vrf-item-top">
            <span class="vrf-crs-id">${escapeHtml(crsId)}</span>
            <span class="vrf-item-badges">
              ${isEdited ? `<span class="vrf-badge edited">수정됨</span>` : ""}
              <span class="vrf-badge ${escapeHtml(statusMeta.key)}">${escapeHtml(statusMeta.label)}</span>
            </span>
          </div>
          <div class="vrf-item-title">${escapeHtml(row.title_ko || "")}</div>
          <div class="vrf-item-meta">
            <span class="vrf-meta-chips">
              <span class="vrf-domain-tag">${escapeHtml(row.domain || "REQ")}</span>
              ${row.asil ? `<span>${escapeHtml(row.asil)}</span>` : ""}
            </span>
            <span class="vrf-link-count">링크 ${links}</span>
          </div>
        </button>`;
      })
      .join("");
  }

  function renderFull(st) {
    if (!st || !st.containerEl) return;

    const totalFiltered = st.filteredRtm.length;
    const totalLinks = st.filteredRtm.reduce((acc, r) => acc + countTraceLinks(r), 0);

    st.containerEl.innerHTML = `
      <div class="vrf-root">
        <div class="vrf-toolbar">
          <div class="vrf-toolbar-left">
            <span class="vrf-title">인터랙티브 요구사항 추적 관계</span>
            <span class="vrf-kpi-pill blue">CRS ${totalFiltered}건</span>
            <span class="vrf-kpi-pill">추적 링크 ${totalLinks}개</span>
          </div>
          <div class="vrf-mode-toggle" role="tablist" aria-label="추적 다이어그램 표시 모드">
            <button type="button" class="vrf-mode-btn${st.viewMode === "focus" ? " active" : ""}" data-view-mode="focus" role="tab" aria-selected="${st.viewMode === "focus" ? "true" : "false"}">선택 항목 집중 보기</button>
            <button type="button" class="vrf-mode-btn${st.viewMode === "all" ? " active" : ""}" data-view-mode="all" role="tab" aria-selected="${st.viewMode === "all" ? "true" : "false"}">전체 흐름 목록 보기</button>
          </div>
        </div>

        <div class="vrf-workspace">
          <aside class="vrf-sidebar" aria-label="CRS 요구사항 선택 목록">
            <div class="vrf-sidebar-head">
              <span>CRS 목록 (${totalFiltered})</span>
              <span class="vrf-kbd-hint">↑ / ↓</span>
            </div>
            <div class="vrf-list" role="listbox" tabindex="0" aria-label="CRS 요구사항 목록">
              ${renderListHtml(st)}
            </div>
          </aside>

          <div class="vrf-main">
            <div class="vrf-diagram-card">
              <div class="vrf-col-headers">
                <div class="vrf-col-head"><span class="vrf-col-dot"></span>고객 요구사항 (CRS)</div>
                <div class="vrf-col-head"><span class="vrf-col-dot mid"></span>설계 사양서 (SyRS / SRS)</div>
                <div class="vrf-col-head"><span class="vrf-col-dot end"></span>시험 사양서 (SyRTS / SRTS)</div>
              </div>
              <div class="vrf-svg-scroll" data-vrf-diagram>
                ${renderDiagramSvg(st)}
              </div>
            </div>

            <div data-vrf-inspector>
              ${renderInspectorHtml(st)}
            </div>
          </div>
        </div>
      </div>
    `;
  }

  function updateDynamicPanels(st, scrollListItem) {
    if (!st || !st.containerEl) return;

    const listEl = st.containerEl.querySelector(".vrf-list");
    if (listEl) {
      const items = listEl.querySelectorAll(".vrf-item");
      items.forEach((el) => {
        const isActive = el.getAttribute("data-crs-id") === st.selectedCrsId;
        el.classList.toggle("active", isActive);
        el.setAttribute("aria-selected", isActive ? "true" : "false");
        if (isActive && scrollListItem && typeof el.scrollIntoView === "function") {
          el.scrollIntoView({ block: "nearest", behavior: "smooth" });
        }
      });
    }

    const modeBtns = st.containerEl.querySelectorAll(".vrf-mode-btn");
    modeBtns.forEach((btn) => {
      const active = btn.getAttribute("data-view-mode") === st.viewMode;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });

    const diagHost = st.containerEl.querySelector("[data-vrf-diagram]");
    if (diagHost) {
      diagHost.innerHTML = renderDiagramSvg(st);
    }

    const inspHost = st.containerEl.querySelector("[data-vrf-inspector]");
    if (inspHost) {
      inspHost.innerHTML = renderInspectorHtml(st);
    }
  }

  function selectCrsInternal(st, crsId, nodeOverride, emitCallback, scrollListItem) {
    if (!st || !crsId) return;
    const prevCrs = st.selectedCrsId;
    st.selectedCrsId = crsId;
    st.selectedNode = nodeOverride || {
      type: "crs",
      id: crsId,
      crsId,
      placeholder: false,
    };

    updateDynamicPanels(st, scrollListItem);

    if (emitCallback && prevCrs !== crsId && st.options.onSelectCrs) {
      try {
        st.options.onSelectCrs(crsId);
      } catch (_err) {
        // Ignore callback errors to keep diagram responsive
      }
    }
  }

  function handleContainerClick(event) {
    if (!state) return;
    const target = event.target;
    if (!target || typeof target.closest !== "function") return;

    // 1. View mode toggle
    const modeBtn = target.closest(".vrf-mode-btn");
    if (modeBtn) {
      const mode = modeBtn.getAttribute("data-view-mode");
      if (mode && mode !== state.viewMode) {
        state.viewMode = mode;
        updateDynamicPanels(state, false);
      }
      return;
    }

    // 2. Left CRS list item
    const listItem = target.closest(".vrf-item");
    if (listItem) {
      const crsId = listItem.getAttribute("data-crs-id");
      if (crsId) {
        selectCrsInternal(state, crsId, null, true, false);
      }
      return;
    }

    // 3. Jump to spec tab button
    const jumpBtn = target.closest(".vrf-jump-btn");
    if (jumpBtn) {
      const specTab = jumpBtn.getAttribute("data-jump-tab");
      const crsId = jumpBtn.getAttribute("data-jump-crs");
      if (specTab && crsId && state.options.onJumpSpecTab) {
        state.options.onJumpSpecTab(specTab, crsId);
      }
      return;
    }

    // 4. Inspector linked-node chip
    const chip = target.closest(".vrf-link-chip");
    if (chip) {
      const nType = chip.getAttribute("data-insp-type");
      const nId = chip.getAttribute("data-insp-id");
      const nCrs = chip.getAttribute("data-insp-crs");
      if (nType && nCrs) {
        selectCrsInternal(
          state,
          nCrs,
          { type: nType, id: nId || "", crsId: nCrs, placeholder: !nId },
          true,
          false
        );
      }
      return;
    }

    // 5. SVG Node click
    const svgNode = target.closest(".vrf-node");
    if (svgNode) {
      const nType = svgNode.getAttribute("data-node-type");
      const nId = svgNode.getAttribute("data-node-id") || "";
      const nCrs = svgNode.getAttribute("data-crs-id") || "";
      const isPh = svgNode.getAttribute("data-placeholder") === "1";
      if (nType && nCrs) {
        selectCrsInternal(
          state,
          nCrs,
          { type: nType, id: nId, crsId: nCrs, placeholder: isPh },
          true,
          true
        );
      }
    }
  }

  function handleContainerKeyDown(event) {
    if (!state || !state.filteredRtm.length) return;
    const target = event.target;
    if (!target || typeof target.closest !== "function") return;

    // Keyboard Up/Down navigation in left CRS list
    if (target.closest(".vrf-sidebar")) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const list = state.filteredRtm;
        const curIdx = list.findIndex((r) => r.crs_id === state.selectedCrsId);
        const delta = event.key === "ArrowDown" ? 1 : -1;
        const nextIdx =
          curIdx < 0
            ? 0
            : Math.max(0, Math.min(list.length - 1, curIdx + delta));
        const nextRow = list[nextIdx];
        if (nextRow && nextRow.crs_id) {
          selectCrsInternal(state, String(nextRow.crs_id), null, true, true);
        }
      }
      return;
    }

    // Enter/Space on focused SVG node
    if ((event.key === "Enter" || event.key === " ") && target.closest(".vrf-node")) {
      event.preventDefault();
      const svgNode = target.closest(".vrf-node");
      const nType = svgNode.getAttribute("data-node-type");
      const nId = svgNode.getAttribute("data-node-id") || "";
      const nCrs = svgNode.getAttribute("data-crs-id") || "";
      const isPh = svgNode.getAttribute("data-placeholder") === "1";
      if (nType && nCrs) {
        selectCrsInternal(
          state,
          nCrs,
          { type: nType, id: nId, crsId: nCrs, placeholder: isPh },
          true,
          true
        );
      }
    }
  }

  function unmount() {
    if (!state) return;
    if (state.containerEl) {
      state.containerEl.removeEventListener("click", handleContainerClick);
      state.containerEl.removeEventListener("keydown", handleContainerKeyDown);
      state.containerEl.innerHTML = "";
    }
    state = null;
  }

  function mount(containerEl, dataset, options) {
    unmount();
    if (!containerEl) return;

    injectStyles();

    const opts = options || {};
    const targetCrsIds =
      opts.targetCrsIds instanceof Set
        ? new Set(opts.targetCrsIds)
        : Array.isArray(opts.targetCrsIds)
          ? new Set(opts.targetCrsIds)
          : null;

    const editedCrsIds =
      opts.editedCrsIds instanceof Set
        ? new Set(opts.editedCrsIds)
        : Array.isArray(opts.editedCrsIds)
          ? new Set(opts.editedCrsIds)
          : new Set();

    const normalizedOpts = {
      targetCrsIds,
      selectedCrsId: opts.selectedCrsId ? String(opts.selectedCrsId) : null,
      editedCrsIds,
      searchQuery: String(opts.searchQuery || "").trim(),
      flaggedOnly: Boolean(opts.flaggedOnly),
      onSelectCrs: typeof opts.onSelectCrs === "function" ? opts.onSelectCrs : null,
      onJumpSpecTab: typeof opts.onJumpSpecTab === "function" ? opts.onJumpSpecTab : null,
    };

    const index = buildIndex(dataset || {});
    const filteredRtm = filterRtmRows(index.rtm, normalizedOpts);

    let initialCrsId = null;
    if (
      normalizedOpts.selectedCrsId &&
      filteredRtm.some((r) => String(r.crs_id) === normalizedOpts.selectedCrsId)
    ) {
      initialCrsId = normalizedOpts.selectedCrsId;
    } else if (filteredRtm.length > 0) {
      initialCrsId = String(filteredRtm[0].crs_id);
    }

    state = {
      containerEl,
      dataset: dataset || {},
      options: normalizedOpts,
      index,
      filteredRtm,
      viewMode: "focus",
      selectedCrsId: initialCrsId,
      selectedNode: initialCrsId
        ? { type: "crs", id: initialCrsId, crsId: initialCrsId, placeholder: false }
        : null,
    };

    renderFull(state);
    containerEl.addEventListener("click", handleContainerClick);
    containerEl.addEventListener("keydown", handleContainerKeyDown);
  }

  function setSelected(crsId) {
    if (!state || !crsId) return;
    const id = String(crsId);
    if (!state.filteredRtm.some((r) => String(r.crs_id) === id)) return;
    selectCrsInternal(state, id, null, false, true);
  }

  window.VSPEC_RTM_FLOW = {
    mount,
    setSelected,
    unmount,
  };
})();
