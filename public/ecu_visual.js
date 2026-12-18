/* ==========================================================================
   V-SPEC 3D Exploded Automotive ECU & Volumetric Blue AI Data Layer Module
   Apple AirPods Pro Studio Precision (60%) + LLM Matrix Visualization (40%)
   Public API: window.VSPEC_ECU_VISUAL
   ========================================================================== */
(() => {
  "use strict";

  const STYLE_ID = "vspec-ecu-visual-styles";

  const DEFAULT_ASSETS = {
    top: "./assets/ecu_top.webp",
    pcb: "./assets/ecu_pcb.webp",
    base: "./assets/ecu_base.webp",
    full: "./assets/ecu_full.webp",
  };

  const STAGE_DEFS = {
    CRS: { label: "CRS", ko: "고객 요구사항", side: "left", slabs: [0, 1, 2], countKey: "crs", defaultUnit: "건" },
    SyRS: { label: "SyRS", ko: "시스템 사양서", side: "left", slabs: [3, 4, 5], countKey: "syrs", defaultUnit: "건" },
    SRS: { label: "SRS", ko: "SW 사양서", side: "right", slabs: [0, 1], countKey: "srs", defaultUnit: "건" },
    SyRTS: { label: "SyRTS", ko: "시스템 시험", side: "right", slabs: [2], countKey: "syrts", defaultUnit: "건" },
    SRTS: { label: "SRTS", ko: "SW 시험", side: "right", slabs: [3, 4], countKey: "srts", defaultUnit: "건" },
    RTM: { label: "RTM", ko: "추적성 매트릭스", side: "right", slabs: [5], countKey: "rtm", defaultUnit: "건" },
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
      .vspec-ecu-root {
        position: relative;
        width: 100%;
        min-height: 300px;
        height: 100%;
        overflow: hidden;
        border-radius: 14px;
        user-select: none;
        -webkit-user-select: none;
        background: radial-gradient(ellipse 75% 65% at 50% 48%, rgba(37, 99, 235, 0.08) 0%, rgba(15, 23, 42, 0.01) 68%, transparent 100%);
      }
      [data-theme="dark"] .vspec-ecu-root {
        background: radial-gradient(ellipse 78% 68% at 50% 48%, rgba(59, 130, 246, 0.16) 0%, rgba(15, 23, 42, 0.12) 66%, transparent 100%);
      }
      .vspec-ecu-stage {
        position: relative;
        width: 100%;
        height: 100%;
        min-height: 390px;
        padding-top: 22px;
        perspective: 1400px;
        transform-style: preserve-3d;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .vspec-ecu-canvas {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        pointer-events: none;
        z-index: 2;
      }
      .vspec-ecu-scene {
        position: relative;
        width: 100%;
        height: 100%;
        min-height: 300px;
        transform-style: preserve-3d;
        display: flex;
        align-items: center;
        justify-content: center;
        will-change: transform;
      }

      /* Left & Right Volumetric Blue 3D Data Wings */
      .vspec-ecu-wing {
        position: absolute;
        top: 50%;
        display: flex;
        align-items: center;
        gap: 6px;
        transform-style: preserve-3d;
        z-index: 3;
        opacity: 0;
        transition: opacity 0.9s cubic-bezier(0.16, 1, 0.3, 1), transform 1.2s cubic-bezier(0.16, 1, 0.3, 1);
      }
      .vspec-ecu-wing.left {
        left: 3.5%;
        transform: translate3d(18px, -50%, 0) rotateY(28deg) skewY(6deg);
      }
      .vspec-ecu-wing.right {
        right: 3.5%;
        transform: translate3d(-18px, -50%, 0) rotateY(-28deg) skewY(-6deg);
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-wing.left {
        opacity: 1;
        transform: translate3d(0, -50%, 0) rotateY(28deg) skewY(6deg);
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-wing.right {
        opacity: 1;
        transform: translate3d(0, -50%, 0) rotateY(-28deg) skewY(-6deg);
      }

      .vspec-ecu-slab {
        position: relative;
        width: 30px;
        height: 132px;
        border-radius: 6px;
        border: 1px solid rgba(59, 130, 246, 0.42);
        background: linear-gradient(180deg, rgba(96, 165, 250, 0.22) 0%, rgba(37, 99, 235, 0.14) 100%);
        backdrop-filter: blur(2px);
        box-shadow: 0 6px 18px rgba(37, 99, 235, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.32);
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        grid-template-rows: repeat(12, 1fr);
        gap: 2px;
        padding: 4px 3px;
        cursor: pointer;
        opacity: 0;
        transform: translateY(10px) scale(0.95);
        transition:
          opacity 0.65s cubic-bezier(0.16, 1, 0.3, 1),
          transform 0.65s cubic-bezier(0.16, 1, 0.3, 1),
          border-color 0.22s ease,
          box-shadow 0.22s ease,
          filter 0.22s ease;
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-slab {
        opacity: 1;
        transform: translateY(0) scale(1);
      }
      .vspec-ecu-slab:hover,
      .vspec-ecu-slab.is-highlighted {
        border-color: #60a5fa;
        box-shadow: 0 0 20px rgba(59, 130, 246, 0.55), inset 0 0 10px rgba(147, 197, 253, 0.38);
        transform: translateY(-4px) scale(1.04) !important;
        z-index: 6;
      }
      .vspec-ecu-slab.is-dimmed {
        opacity: 0.36 !important;
      }
      .vspec-ecu-slab.is-conflict-alert {
        border-color: rgba(220, 38, 38, 0.78);
        box-shadow: 0 0 18px rgba(220, 38, 38, 0.35), inset 0 0 8px rgba(248, 113, 113, 0.25);
      }
      .vspec-ecu-cell {
        border-radius: 1.5px;
        background: rgba(96, 165, 250, 0.22);
        transition: background 0.35s ease, opacity 0.35s ease;
      }
      .vspec-ecu-cell.lit {
        background: rgba(147, 197, 253, 0.92);
        box-shadow: 0 0 4px rgba(59, 130, 246, 0.8);
      }
      .vspec-ecu-slab.is-conflict-alert .vspec-ecu-cell.lit {
        background: rgba(248, 113, 113, 0.95);
        box-shadow: 0 0 5px rgba(220, 38, 38, 0.85);
      }

      /* Depth-graded blue slabs (outer lighter -> inner deeper #0055FF) */
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="0"] { background: linear-gradient(180deg, rgba(96, 165, 250, 0.16), rgba(96, 165, 250, 0.08)); border-color: rgba(96, 165, 250, 0.34); }
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="1"] { background: linear-gradient(180deg, rgba(96, 165, 250, 0.22), rgba(59, 130, 246, 0.12)); border-color: rgba(96, 165, 250, 0.42); }
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="2"] { background: linear-gradient(180deg, rgba(59, 130, 246, 0.26), rgba(37, 99, 235, 0.16)); border-color: rgba(59, 130, 246, 0.50); }
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="3"] { background: linear-gradient(180deg, rgba(37, 99, 235, 0.30), rgba(37, 99, 235, 0.20)); border-color: rgba(37, 99, 235, 0.58); }
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="4"] { background: linear-gradient(180deg, rgba(29, 78, 216, 0.36), rgba(0, 85, 255, 0.24)); border-color: rgba(37, 99, 235, 0.68); }
      .vspec-ecu-wing.left .vspec-ecu-slab[data-depth="5"] { background: linear-gradient(180deg, rgba(0, 85, 255, 0.42), rgba(0, 85, 255, 0.28)); border-color: rgba(0, 85, 255, 0.78); }

      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="0"] { background: linear-gradient(180deg, rgba(0, 85, 255, 0.42), rgba(0, 85, 255, 0.28)); border-color: rgba(0, 85, 255, 0.78); }
      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="1"] { background: linear-gradient(180deg, rgba(29, 78, 216, 0.36), rgba(0, 85, 255, 0.24)); border-color: rgba(37, 99, 235, 0.68); }
      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="2"] { background: linear-gradient(180deg, rgba(37, 99, 235, 0.30), rgba(37, 99, 235, 0.20)); border-color: rgba(37, 99, 235, 0.58); }
      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="3"] { background: linear-gradient(180deg, rgba(59, 130, 246, 0.26), rgba(37, 99, 235, 0.16)); border-color: rgba(59, 130, 246, 0.50); }
      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="4"] { background: linear-gradient(180deg, rgba(96, 165, 250, 0.22), rgba(59, 130, 246, 0.12)); border-color: rgba(96, 165, 250, 0.42); }
      .vspec-ecu-wing.right .vspec-ecu-slab[data-depth="5"] { background: linear-gradient(180deg, rgba(96, 165, 250, 0.16), rgba(96, 165, 250, 0.08)); border-color: rgba(96, 165, 250, 0.34); }

      /* Center 3-Tier Exploded ECU Hardware (Apple Studio Style) */
      .vspec-ecu-hardware {
        position: relative;
        width: min(250px, 40%);
        aspect-ratio: 960 / 1089;
        transform-style: preserve-3d;
        z-index: 4;
        pointer-events: none;
      }
      .vspec-ecu-layer {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: contain;
        will-change: transform;
        transition: transform 1.95s cubic-bezier(0.16, 1, 0.3, 1), filter 0.35s ease;
        filter: drop-shadow(0 12px 20px rgba(15, 23, 42, 0.22));
      }
      [data-theme="dark"] .vspec-ecu-layer {
        filter: drop-shadow(0 14px 26px rgba(0, 0, 0, 0.65));
      }
      .vspec-ecu-layer.top {
        z-index: 3;
        transform: translate3d(0, 22%, 0);
      }
      .vspec-ecu-layer.pcb {
        z-index: 2;
        transform: translate3d(0, 0, 0);
      }
      .vspec-ecu-layer.base {
        z-index: 1;
        transform: translate3d(0, -20%, 0);
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-layer.top {
        transform: translate3d(0, -2%, 0);
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-layer.base {
        transform: translate3d(0, 2%, 0);
      }
      .vspec-ecu-root.is-parallax-ready .vspec-ecu-layer {
        transition: filter 0.35s ease;
      }

      /* Studio Floor Contact Shadow */
      .vspec-ecu-shadow {
        position: absolute;
        left: 50%;
        bottom: 2%;
        width: 78%;
        height: 14%;
        transform: translateX(-50%);
        border-radius: 50%;
        background: radial-gradient(ellipse at center, rgba(15, 23, 42, 0.34) 0%, rgba(15, 23, 42, 0.12) 48%, transparent 74%);
        filter: blur(8px);
        z-index: 0;
        transition: opacity 1.4s ease, transform 1.4s ease;
        opacity: 0.55;
      }
      [data-theme="dark"] .vspec-ecu-shadow {
        background: radial-gradient(ellipse at center, rgba(0, 0, 0, 0.72) 0%, rgba(37, 99, 235, 0.18) 52%, transparent 76%);
      }
      .vspec-ecu-root.is-exploded .vspec-ecu-shadow {
        opacity: 0.9;
        transform: translateX(-50%) scaleX(1.06);
      }

      /* PCB Analyzing Pulse Ring */
      .vspec-ecu-pcb-pulse {
        position: absolute;
        left: 50%;
        top: 47%;
        width: 68%;
        height: 22%;
        transform: translate(-50%, -50%) scale(0.8);
        border-radius: 50%;
        border: 1.5px solid rgba(59, 130, 246, 0.75);
        box-shadow: 0 0 24px rgba(37, 99, 235, 0.45);
        opacity: 0;
        pointer-events: none;
        z-index: 2;
      }
      .vspec-ecu-root[data-mode="analyzing"] .vspec-ecu-pcb-pulse {
        animation: vspecPcbPulse 1.5s cubic-bezier(0.16, 1, 0.3, 1) infinite;
      }
      @keyframes vspecPcbPulse {
        0% { opacity: 0.85; transform: translate(-50%, -50%) scale(0.7); }
        100% { opacity: 0; transform: translate(-50%, -50%) scale(1.45); }
      }

      /* Top Pin Labels Bar (CRS · SyRS | SRS · SyRTS · SRTS · RTM) */
      .vspec-ecu-pins {
        position: absolute;
        top: 0;
        left: 4px;
        right: 4px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        z-index: 7;
        pointer-events: none;
      }
      .vspec-ecu-pin-group {
        display: flex;
        align-items: center;
        gap: 4px;
        pointer-events: auto;
      }
      .vspec-ecu-pin {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 3px 7px;
        border-radius: 999px;
        font-family: "JetBrains Mono", "Pretendard Variable", "Pretendard", "Malgun Gothic", ui-monospace, monospace;
        font-size: 10px;
        font-weight: 600;
        border: 1px solid rgba(59, 130, 246, 0.32);
        background: rgba(15, 23, 42, 0.72);
        color: #e2e8f0;
        cursor: pointer;
        backdrop-filter: blur(6px);
        transition: all 0.16s ease;
      }
      [data-theme="light"] .vspec-ecu-pin {
        background: rgba(255, 255, 255, 0.86);
        color: #0f172a;
        border-color: rgba(37, 99, 235, 0.28);
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
      }
      .vspec-ecu-pin:hover,
      .vspec-ecu-pin.is-highlighted {
        background: #2563eb;
        color: #ffffff;
        border-color: #60a5fa;
        transform: translateY(-1px);
      }
      .vspec-ecu-pin-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #60a5fa;
      }
      .vspec-ecu-pin.has-alert .vspec-ecu-pin-dot {
        background: #dc2626;
        box-shadow: 0 0 6px rgba(220, 38, 38, 0.8);
      }

      /* Bottom Status Pill */
      .vspec-ecu-status {
        position: absolute;
        left: 50%;
        bottom: 10px;
        transform: translateX(-50%);
        z-index: 7;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 3px 10px;
        border-radius: 999px;
        font-family: "JetBrains Mono", "Pretendard Variable", "Pretendard", "Malgun Gothic", ui-monospace, monospace;
        font-size: 10.5px;
        font-weight: 500;
        background: rgba(15, 23, 42, 0.72);
        color: #cbd5e1;
        border: 1px solid rgba(255, 255, 255, 0.12);
        backdrop-filter: blur(6px);
        white-space: nowrap;
      }
      [data-theme="light"] .vspec-ecu-status {
        background: rgba(255, 255, 255, 0.88);
        color: #334155;
        border-color: rgba(15, 23, 42, 0.1);
      }
      .vspec-ecu-status-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #3b82f6;
      }
      .vspec-ecu-root[data-mode="analyzing"] .vspec-ecu-status-dot {
        background: #60a5fa;
        box-shadow: 0 0 8px #3b82f6;
      }
      .vspec-ecu-root[data-mode="conflict"] .vspec-ecu-status-dot {
        background: #dc2626;
        box-shadow: 0 0 8px #dc2626;
      }
      .vspec-ecu-root[data-mode="complete"] .vspec-ecu-status-dot {
        background: #10b981;
      }

      /* Floating Mini Tooltip */
      .vspec-ecu-tooltip {
        position: absolute;
        z-index: 12;
        pointer-events: none;
        padding: 6px 10px;
        border-radius: 8px;
        background: rgba(9, 9, 11, 0.92);
        color: #f8fafc;
        border: 1px solid rgba(96, 165, 250, 0.38);
        font-size: 11.5px;
        line-height: 1.4;
        box-shadow: 0 8px 20px rgba(0, 0, 0, 0.35);
        opacity: 0;
        transform: translate(-50%, -100%) translateY(-6px);
        transition: opacity 0.14s ease;
        white-space: nowrap;
      }
      .vspec-ecu-tooltip.visible { opacity: 1; }
      .vspec-ecu-tooltip strong { font-family: "JetBrains Mono", "Pretendard Variable", "Pretendard", "Malgun Gothic", monospace; color: #93c5fd; }

      /* Fallback SVG if images fail */
      .vspec-ecu-fallback-svg {
        width: 100%;
        height: 100%;
        display: block;
      }

      @media (max-width: 720px) {
        .vspec-ecu-slab { width: 20px; height: 100px; }
        .vspec-ecu-wing { gap: 4px; }
        .vspec-ecu-hardware { width: 170px; }
        .vspec-ecu-pin { font-size: 9.5px; padding: 2px 6px; }
      }
      @media (prefers-reduced-motion: reduce) {
        .vspec-ecu-layer, .vspec-ecu-wing, .vspec-ecu-slab {
          transition: none !important;
          animation: none !important;
        }
      }
    `;
    document.head.appendChild(style);
  }

  function createFallbackSvg() {
    return `
      <svg class="vspec-ecu-fallback-svg" viewBox="0 0 240 270" fill="none" role="img" aria-label="ECU 3D 분해도 폴백">
        <polygon points="120,24 212,64 120,104 28,64" fill="#cbd5e1" stroke="#64748b" stroke-width="1.5"/>
        <polygon points="120,102 208,140 120,178 32,140" fill="#1e3a5f" stroke="#60a5fa" stroke-width="1.5"/>
        <rect x="96" y="128" width="48" height="24" rx="4" fill="#334155" stroke="#93c5fd"/>
        <polygon points="120,178 212,218 120,256 28,218" fill="#94a3b8" stroke="#475569" stroke-width="1.5"/>
      </svg>
    `;
  }

  function buildWingHtml(side) {
    const slabMap =
      side === "left"
        ? ["CRS", "CRS", "CRS", "SyRS", "SyRS", "SyRS"]
        : ["SRS", "SRS", "SyRTS", "SRTS", "SRTS", "RTM"];
    return `
      <div class="vspec-ecu-wing ${side}" data-wing="${side}">
        ${slabMap
          .map((stageKey, idx) => {
            const cells = Array.from({ length: 36 }, (_, ci) => `<span class="vspec-ecu-cell" data-ci="${ci}"></span>`).join("");
            const delayMs = 240 + idx * 75;
            return `<div class="vspec-ecu-slab" data-stage="${stageKey}" data-depth="${idx}" style="transition-delay:${delayMs}ms" tabindex="0" role="button" aria-label="${escapeHtml(stageKey)} 레이어">${cells}</div>`;
          })
          .join("")}
      </div>
    `;
  }

  // Singleton runtime instance
  let inst = null;

  function resolveContainer(containerEl) {
    if (!containerEl) return null;
    if (typeof containerEl === "string") return document.querySelector(containerEl);
    return containerEl;
  }

  function mount(containerEl, options = {}) {
    unmount();
    const el = resolveContainer(containerEl);
    if (!el) return;

    injectStylesOnce();

    const assets = Object.assign({}, DEFAULT_ASSETS, window.__VSPEC_ECU_ASSETS__ || {});
    const reducedMotion = Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );

    const counts = Object.assign(
      { crs: 355, syrs: 88, srs: 88, syrts: 88, srts: 176, rtm: 88, conflicts: 13 },
      options.counts || {}
    );
    const mode = options.mode || (counts.conflicts > 0 ? "conflict" : "idle");

    el.innerHTML = `
      <div class="vspec-ecu-root" data-mode="${escapeHtml(mode)}">
        <div class="vspec-ecu-pins">
          <div class="vspec-ecu-pin-group">
            <button type="button" class="vspec-ecu-pin" data-pin="CRS"><span class="vspec-ecu-pin-dot"></span>CRS</button>
            <button type="button" class="vspec-ecu-pin" data-pin="SyRS"><span class="vspec-ecu-pin-dot"></span>SyRS</button>
          </div>
          <div class="vspec-ecu-pin-group">
            <button type="button" class="vspec-ecu-pin" data-pin="SRS"><span class="vspec-ecu-pin-dot"></span>SRS</button>
            <button type="button" class="vspec-ecu-pin" data-pin="SyRTS"><span class="vspec-ecu-pin-dot"></span>SyRTS</button>
            <button type="button" class="vspec-ecu-pin" data-pin="SRTS"><span class="vspec-ecu-pin-dot"></span>SRTS</button>
            <button type="button" class="vspec-ecu-pin ${counts.conflicts > 0 ? "has-alert" : ""}" data-pin="RTM"><span class="vspec-ecu-pin-dot"></span>RTM</button>
          </div>
        </div>

        <div class="vspec-ecu-stage">
          <canvas class="vspec-ecu-canvas" aria-hidden="true"></canvas>
          <div class="vspec-ecu-scene">
            ${buildWingHtml("left")}
            <div class="vspec-ecu-hardware">
              <div class="vspec-ecu-shadow"></div>
              <div class="vspec-ecu-pcb-pulse"></div>
              <img class="vspec-ecu-layer base" src="${escapeHtml(assets.base)}" alt="ECU 알루미늄 베이스 트레이" draggable="false" />
              <img class="vspec-ecu-layer pcb" src="${escapeHtml(assets.pcb)}" alt="ECU 메인 PCB 및 MCU 모듈" draggable="false" />
              <img class="vspec-ecu-layer top" src="${escapeHtml(assets.top)}" alt="ECU 상판 방열 하우징" draggable="false" />
            </div>
            ${buildWingHtml("right")}
          </div>
        </div>

        <div class="vspec-ecu-status">
          <span class="vspec-ecu-status-dot"></span>
          <span class="vspec-ecu-status-text">V-MODEL LIVE · CRS → PCB → RTM</span>
        </div>
        <div class="vspec-ecu-tooltip" role="tooltip"></div>
      </div>
    `;

    const root = el.querySelector(".vspec-ecu-root");
    const stage = el.querySelector(".vspec-ecu-stage");
    const canvas = el.querySelector(".vspec-ecu-canvas");
    const ctx = canvas.getContext("2d");
    const hw = el.querySelector(".vspec-ecu-hardware");
    const imgTop = el.querySelector(".vspec-ecu-layer.top");
    const imgPcb = el.querySelector(".vspec-ecu-layer.pcb");
    const imgBase = el.querySelector(".vspec-ecu-layer.base");
    const leftWing = el.querySelector(".vspec-ecu-wing.left");
    const rightWing = el.querySelector(".vspec-ecu-wing.right");
    const tooltip = el.querySelector(".vspec-ecu-tooltip");
    const statusText = el.querySelector(".vspec-ecu-status-text");

    // Image error graceful fallback -> ecu_full.webp -> inline SVG
    let fallbackTriggered = false;
    const handleImgError = () => {
      if (fallbackTriggered) return;
      fallbackTriggered = true;
      if (assets.full) {
        hw.innerHTML = `<div class="vspec-ecu-shadow"></div><img class="vspec-ecu-layer pcb" src="${escapeHtml(assets.full)}" alt="ECU 통합 모델" draggable="false" />`;
        const fullImg = hw.querySelector("img");
        if (fullImg) {
          fullImg.addEventListener("error", () => {
            hw.innerHTML = createFallbackSvg();
          });
        }
      } else {
        hw.innerHTML = createFallbackSvg();
      }
    };
    [imgTop, imgPcb, imgBase].forEach((img) => img && img.addEventListener("error", handleImgError));

    // Particles along 12 Cubic Bezier streams (6 left->PCB, 6 PCB->right)
    const particles = [];
    for (let s = 0; s < 12; s++) {
      for (let p = 0; p < 3; p++) {
        particles.push({
          stream: s,
          t: (p / 3 + (s * 0.13) % 1) % 1,
          speed: 0.0042 + (s % 3) * 0.0009,
          radius: 1.8 + (p % 2) * 0.9,
        });
      }
    }

    inst = {
      el,
      root,
      stage,
      canvas,
      ctx,
      imgTop,
      imgPcb,
      imgBase,
      leftWing,
      rightWing,
      tooltip,
      statusText,
      counts,
      mode,
      highlightedStage: null,
      onStageClick: typeof options.onStageClick === "function" ? options.onStageClick : null,
      reducedMotion,
      isVisible: true,
      rafId: null,
      cellTimerId: null,
      explodeTimerId: null,
      parallaxReadyTimerId: null,
      targetX: 0,
      targetY: 0,
      currX: 0,
      currY: 0,
      width: 0,
      height: 0,
      particles,
      listeners: [],
      io: null,
      ro: null,
    };

    // 1. ResizeObserver for crisp HiDPI canvas
    const syncCanvasSize = () => {
      if (!inst) return;
      const rect = stage.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      inst.width = Math.max(rect.width, 300);
      inst.height = Math.max(rect.height, 260);
      canvas.width = Math.round(inst.width * dpr);
      canvas.height = Math.round(inst.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (inst.reducedMotion) drawStreamsFrame(0);
    };
    syncCanvasSize();
    if (typeof ResizeObserver !== "undefined") {
      inst.ro = new ResizeObserver(syncCanvasSize);
      inst.ro.observe(stage);
    }

    // 2. Entrance Explode Animation (non-blocking, 1.8~2.2s)
    if (reducedMotion) {
      root.classList.add("is-exploded", "is-parallax-ready");
    } else {
      inst.explodeTimerId = setTimeout(() => {
        if (!inst) return;
        root.classList.add("is-exploded");
        inst.parallaxReadyTimerId = setTimeout(() => {
          if (inst) root.classList.add("is-parallax-ready");
        }, 2050);
      }, 200);
    }

    // 3. Matrix Cell Subtle Pulse (LLM token activation)
    const pulseMatrixCells = () => {
      if (!inst || !inst.isVisible || document.hidden) return;
      const slabs = root.querySelectorAll(".vspec-ecu-slab");
      slabs.forEach((slab) => {
        const cells = slab.querySelectorAll(".vspec-ecu-cell");
        cells.forEach((c) => c.classList.remove("lit"));
        const litCount = inst.mode === "analyzing" ? 6 : 3;
        for (let k = 0; k < litCount; k++) {
          const idx = Math.floor(Math.random() * cells.length);
          if (cells[idx]) cells[idx].classList.add("lit");
        }
      });
    };
    pulseMatrixCells();
    if (!reducedMotion) {
      inst.cellTimerId = setInterval(pulseMatrixCells, 950);
    }

    // 4. Pointer Parallax (±4.5° restrained Apple-grade motion)
    const addListener = (target, evt, fn, opts) => {
      target.addEventListener(evt, fn, opts);
      inst.listeners.push([target, evt, fn, opts]);
    };

    if (!reducedMotion) {
      addListener(stage, "pointermove", (e) => {
        const rect = stage.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1;
        inst.targetX = Math.max(-1, Math.min(1, nx));
        inst.targetY = Math.max(-1, Math.min(1, ny));
      });
      addListener(stage, "pointerleave", () => {
        inst.targetX = 0;
        inst.targetY = 0;
        hideTooltip();
        if (!inst.lockedStage) highlightStage(null);
      });
    }

    // 5. Stage Pin & Slab Hover / Click Interaction
    const showStageTooltip = (stageKey, anchorEl) => {
      if (!inst || !STAGE_DEFS[stageKey]) return;
      const def = STAGE_DEFS[stageKey];
      const cnt = inst.counts[def.countKey];
      const countText = typeof cnt === "number" ? `${cnt}${def.defaultUnit}` : "-";
      const extra =
        stageKey === "RTM" && inst.counts.conflicts > 0
          ? ` · <span style="color:#fca5a5;">모순 ${inst.counts.conflicts}건</span>`
          : "";
      tooltip.innerHTML = `<strong>${escapeHtml(def.label)}</strong> · ${escapeHtml(def.ko)} (${escapeHtml(countText)})${extra}`;
      const rRoot = root.getBoundingClientRect();
      const rAnchor = anchorEl.getBoundingClientRect();
      const cx = rAnchor.left - rRoot.left + rAnchor.width / 2;
      const cy = Math.max(38, rAnchor.top - rRoot.top);
      tooltip.style.left = `${Math.max(85, Math.min(rRoot.width - 85, cx))}px`;
      tooltip.style.top = `${cy}px`;
      tooltip.classList.add("visible");
    };

    const hideTooltip = () => {
      if (inst && inst.tooltip) inst.tooltip.classList.remove("visible");
    };

    root.querySelectorAll("[data-pin], [data-stage]").forEach((node) => {
      const stageKey = node.dataset.pin || node.dataset.stage;
      addListener(node, "mouseenter", () => {
        highlightStage(stageKey);
        showStageTooltip(stageKey, node);
      });
      addListener(node, "mouseleave", () => {
        hideTooltip();
        highlightStage(null);
      });
      addListener(node, "click", () => {
        if (inst && inst.onStageClick) inst.onStageClick(stageKey);
      });
      addListener(node, "keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          if (inst && inst.onStageClick) inst.onStageClick(stageKey);
        }
      });
    });

    // 6. IntersectionObserver & Visibility Auto-Pause
    if (typeof IntersectionObserver !== "undefined") {
      inst.io = new IntersectionObserver(
        (entries) => {
          if (!inst) return;
          inst.isVisible = Boolean(entries[0]?.isIntersecting);
          if (inst.isVisible && !document.hidden) startLoop();
          else stopLoop();
        },
        { threshold: 0.05 }
      );
      inst.io.observe(root);
    }

    addListener(document, "visibilitychange", () => {
      if (!inst) return;
      if (document.hidden) stopLoop();
      else if (inst.isVisible) startLoop();
    });

    applyVisualMode();
    if (reducedMotion) {
      drawStreamsFrame(0);
    } else {
      startLoop();
    }
  }

  function applyParallax() {
    if (!inst || !inst.root.classList.contains("is-parallax-ready")) return;
    inst.currX += (inst.targetX - inst.currX) * 0.08;
    inst.currY += (inst.targetY - inst.currY) * 0.08;
    const x = inst.currX;
    const y = inst.currY;

    // Differentiated hardware layer depth (restrained within ±4.5deg)
    const rotY = x * 4.2;
    const rotX = -y * 3.0;
    if (inst.imgTop) {
      inst.imgTop.style.transform = `translate3d(${(x * 10).toFixed(2)}px, calc(-2% + ${(y * 6).toFixed(2)}px), 24px) rotateY(${rotY.toFixed(2)}deg) rotateX(${rotX.toFixed(2)}deg)`;
    }
    if (inst.imgPcb) {
      inst.imgPcb.style.transform = `translate3d(${(x * 4).toFixed(2)}px, ${(y * 2.5).toFixed(2)}px, 0px) rotateY(${(rotY * 0.7).toFixed(2)}deg) rotateX(${(rotX * 0.7).toFixed(2)}deg)`;
    }
    if (inst.imgBase) {
      inst.imgBase.style.transform = `translate3d(${(-x * 5).toFixed(2)}px, calc(2% + ${(-y * 3).toFixed(2)}px), -20px) rotateY(${(rotY * 0.5).toFixed(2)}deg) rotateX(${(rotX * 0.5).toFixed(2)}deg)`;
    }
    if (inst.leftWing) {
      inst.leftWing.style.transform = `translate3d(${(x * -7).toFixed(2)}px, calc(-50% + ${(y * 5).toFixed(2)}px), 10px) rotateY(${(28 + x * 4.5).toFixed(2)}deg) skewY(6deg)`;
    }
    if (inst.rightWing) {
      inst.rightWing.style.transform = `translate3d(${(x * -7).toFixed(2)}px, calc(-50% + ${(y * 5).toFixed(2)}px), 10px) rotateY(${(-28 + x * 4.5).toFixed(2)}deg) skewY(-6deg)`;
    }
  }

  function cubicPoint(t, p0, p1, p2, p3) {
    const mt = 1 - t;
    const mt2 = mt * mt;
    const t2 = t * t;
    return {
      x: mt2 * mt * p0.x + 3 * mt2 * t * p1.x + 3 * mt * t2 * p2.x + t2 * t * p3.x,
      y: mt2 * mt * p0.y + 3 * mt2 * t * p1.y + 3 * mt * t2 * p2.y + t2 * t * p3.y,
    };
  }

  function drawStreamsFrame(dtFactor) {
    if (!inst || !inst.ctx) return;
    const { ctx, width: W, height: H, mode, highlightedStage, counts } = inst;
    ctx.clearRect(0, 0, W, H);

    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const speedMul = mode === "analyzing" ? 2.4 : 1.0;

    const pcbX = W * 0.5;
    const pcbY = H * 0.5;
    const leftX = W * 0.22;
    const rightX = W * 0.78;

    const streams = [];
    // 6 Left -> PCB streams (0..2 CRS, 3..5 SyRS)
    for (let i = 0; i < 6; i++) {
      const yOffset = (i - 2.5) * (H * 0.085);
      const stage = i < 3 ? "CRS" : "SyRS";
      streams.push({
        stage,
        p0: { x: leftX - (2.5 - Math.abs(i - 2.5)) * 10, y: pcbY + yOffset },
        p1: { x: W * 0.34, y: pcbY + yOffset * 0.75 },
        p2: { x: W * 0.42, y: pcbY + yOffset * 0.2 },
        p3: { x: pcbX - W * 0.03, y: pcbY + yOffset * 0.14 },
        isAlert: false,
      });
    }
    // 6 PCB -> Right streams (0..1 SRS, 2 SyRTS, 3..4 SRTS, 5 RTM)
    const rightStages = ["SRS", "SRS", "SyRTS", "SRTS", "SRTS", "RTM"];
    for (let i = 0; i < 6; i++) {
      const yOffset = (i - 2.5) * (H * 0.085);
      const stage = rightStages[i];
      streams.push({
        stage,
        p0: { x: pcbX + W * 0.03, y: pcbY + yOffset * 0.14 },
        p1: { x: W * 0.58, y: pcbY + yOffset * 0.2 },
        p2: { x: W * 0.66, y: pcbY + yOffset * 0.75 },
        p3: { x: rightX + (2.5 - Math.abs(i - 2.5)) * 10, y: pcbY + yOffset },
        isAlert: stage === "RTM" && (mode === "conflict" || counts.conflicts > 0),
      });
    }

    // Draw Bezier ribbons
    streams.forEach((st) => {
      const isHi = highlightedStage && st.stage === highlightedStage;
      const isDim = highlightedStage && st.stage !== highlightedStage;
      let stroke;
      if (st.isAlert) {
        stroke = isHi ? "rgba(220, 38, 38, 0.85)" : isDim ? "rgba(220, 38, 38, 0.16)" : "rgba(220, 38, 38, 0.45)";
      } else {
        const baseAlpha = isDark ? 0.42 : 0.32;
        stroke = isHi
          ? "rgba(59, 130, 246, 0.92)"
          : isDim
          ? "rgba(59, 130, 246, 0.10)"
          : `rgba(37, 99, 235, ${mode === "analyzing" ? baseAlpha + 0.22 : baseAlpha})`;
      }

      ctx.beginPath();
      ctx.moveTo(st.p0.x, st.p0.y);
      ctx.bezierCurveTo(st.p1.x, st.p1.y, st.p2.x, st.p2.y, st.p3.x, st.p3.y);
      ctx.strokeStyle = stroke;
      ctx.lineWidth = isHi ? 2.2 : mode === "analyzing" ? 1.6 : 1.25;
      ctx.stroke();
    });

    // Draw & advance glowing micro-particles
    inst.particles.forEach((pt) => {
      pt.t = (pt.t + pt.speed * speedMul * dtFactor) % 1;
      const st = streams[pt.stream];
      if (!st) return;
      const isHi = highlightedStage && st.stage === highlightedStage;
      const isDim = highlightedStage && st.stage !== highlightedStage;
      if (isDim) return;

      const pos = cubicPoint(pt.t, st.p0, st.p1, st.p2, st.p3);
      const r = isHi ? pt.radius * 1.45 : pt.radius;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, r, 0, Math.PI * 2);
      ctx.fillStyle = st.isAlert ? "#ef4444" : isHi ? "#93c5fd" : "#3b82f6";
      ctx.shadowColor = st.isAlert ? "rgba(220,38,38,0.85)" : "rgba(59,130,246,0.9)";
      ctx.shadowBlur = isHi ? 10 : 6;
      ctx.fill();
      ctx.shadowBlur = 0;
    });
  }

  let lastTs = 0;
  function tick(ts) {
    if (!inst || !inst.isVisible || document.hidden) return;
    const dt = lastTs ? Math.min((ts - lastTs) / 16.67, 2.5) : 1;
    lastTs = ts;
    applyParallax();
    drawStreamsFrame(dt);
    inst.rafId = requestAnimationFrame(tick);
  }

  function startLoop() {
    if (!inst || inst.reducedMotion || inst.rafId) return;
    lastTs = 0;
    inst.rafId = requestAnimationFrame(tick);
  }

  function stopLoop() {
    if (inst && inst.rafId) {
      cancelAnimationFrame(inst.rafId);
      inst.rafId = null;
    }
  }

  function applyVisualMode() {
    if (!inst) return;
    const { root, counts, mode, statusText } = inst;
    root.setAttribute("data-mode", mode);

    const hasConflict = mode === "conflict" || counts.conflicts > 0;
    const rtmPin = root.querySelector('[data-pin="RTM"]');
    if (rtmPin) rtmPin.classList.toggle("has-alert", hasConflict);

    const rtmSlab = root.querySelector('.vspec-ecu-slab[data-stage="RTM"]');
    if (rtmSlab) rtmSlab.classList.toggle("is-conflict-alert", hasConflict);

    if (statusText) {
      if (mode === "analyzing") {
        statusText.textContent = "AI ANALYZING · CRS → PCB → V-MODEL 2.4x";
      } else if (mode === "conflict") {
        statusText.textContent = `V-MODEL TRACE · 모순 ${counts.conflicts}건 검출 · RTM 보류 연동`;
      } else if (mode === "complete") {
        statusText.textContent = `V-MODEL COMPLETE · RTM ${counts.rtm}건 추적 완료`;
      } else {
        statusText.textContent = `V-MODEL LIVE · CRS ${counts.crs}건 → RTM ${counts.rtm}건`;
      }
    }
  }

  function updateCounts(counts = {}) {
    if (!inst) return;
    inst.counts = Object.assign({}, inst.counts, counts);
    applyVisualMode();
  }

  function setAnalysisState(mode = "idle", meta = {}) {
    if (!inst) return;
    const allowed = ["idle", "analyzing", "complete", "conflict"];
    inst.mode = allowed.includes(mode) ? mode : "idle";
    if (meta && typeof meta === "object") {
      if (typeof meta.conflicts === "number") inst.counts.conflicts = meta.conflicts;
      if (typeof meta.rtm === "number") inst.counts.rtm = meta.rtm;
    }
    applyVisualMode();
  }

  function highlightStage(stageKey = null) {
    if (!inst) return;
    const key = stageKey && STAGE_DEFS[stageKey] ? stageKey : null;
    inst.highlightedStage = key;

    inst.root.querySelectorAll(".vspec-ecu-slab").forEach((slab) => {
      const match = key && slab.dataset.stage === key;
      slab.classList.toggle("is-highlighted", Boolean(match));
      slab.classList.toggle("is-dimmed", Boolean(key && !match));
    });
    inst.root.querySelectorAll(".vspec-ecu-pin").forEach((pin) => {
      pin.classList.toggle("is-highlighted", Boolean(key && pin.dataset.pin === key));
    });

    if (inst.reducedMotion) drawStreamsFrame(0);
  }

  function unmount() {
    if (!inst) return;
    stopLoop();
    if (inst.cellTimerId) clearInterval(inst.cellTimerId);
    if (inst.explodeTimerId) clearTimeout(inst.explodeTimerId);
    if (inst.parallaxReadyTimerId) clearTimeout(inst.parallaxReadyTimerId);
    if (inst.io) inst.io.disconnect();
    if (inst.ro) inst.ro.disconnect();
    inst.listeners.forEach(([target, evt, fn, opts]) => target.removeEventListener(evt, fn, opts));
    if (inst.el) inst.el.innerHTML = "";
    inst = null;
  }

  window.VSPEC_ECU_VISUAL = {
    mount,
    updateCounts,
    setAnalysisState,
    highlightStage,
    unmount,
  };
})();
