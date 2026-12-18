/* ==========================================================================
   V-SPEC Commercial SaaS Web Application (Pure Vanilla JS, Zero Build Step)
   ========================================================================== */
(() => {
  "use strict";

  // ------------------------------------------------------------------------
  // 1. Security & Formatting Utilities
  // ------------------------------------------------------------------------
  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function formatSec(totalSec) {
    const s = Math.max(0, Math.floor(totalSec));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}분 ${String(rem).padStart(2, "0")}초`;
  }

  function isoNowKst() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}+09:00`;
  }

  function showToast(message, type = "info") {
    const box = document.getElementById("toast-container");
    if (!box) return;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 220);
    }, 3200);
  }

  let loadingIntervalId = null;
  let loadingStartMs = 0;

  function formatMmSs(totalSec) {
    const s = Math.max(0, Math.floor(totalSec));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  function setLoadingStage(stageNum, stage3Text = null, isError = false) {
    const list = document.getElementById("loading-stages");
    if (!list) return;
    list.querySelectorAll("li").forEach((li) => {
      const n = Number(li.dataset.stage);
      li.classList.remove("active", "done", "error");
      if (n < stageNum) li.classList.add("done");
      else if (n === stageNum) li.classList.add(isError ? "error" : stageNum === 3 ? "done" : "active");
    });
    if (stage3Text) {
      const s3 = document.getElementById("loading-stage3-label");
      if (s3) s3.textContent = stage3Text;
    }
    const spinner = document.getElementById("loading-spinner");
    if (spinner) spinner.style.display = stageNum === 3 ? "none" : "";
  }

  function setLoading(visible, title = "", desc = "", meta = "", stageNum = 1) {
    const ov = document.getElementById("loading-overlay");
    if (!ov) return;
    ov.classList.toggle("hidden", !visible);
    if (title) document.getElementById("loading-title").textContent = title;
    if (desc) document.getElementById("loading-desc").textContent = desc;
    document.getElementById("loading-meta").textContent = meta || "";

    if (loadingIntervalId) {
      clearInterval(loadingIntervalId);
      loadingIntervalId = null;
    }
    if (visible) {
      loadingStartMs = Date.now();
      const elClock = document.getElementById("loading-elapsed");
      if (elClock) elClock.textContent = "00:00";
      setLoadingStage(stageNum, "3. 분석 완료 / 결과 반영", false);
      loadingIntervalId = setInterval(() => {
        const el = document.getElementById("loading-elapsed");
        if (el) el.textContent = formatMmSs((Date.now() - loadingStartMs) / 1000);
      }, 500);
    }
  }

  // Highlight parameters, units, ASIL, hex codes, and prohibition/condition keywords
  const CONDITION_REGEX =
    /([-+]?\d+(?:\.\d+)?\s*(?:mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|kbps|Mbps|KB|MB|℃|°C|Ω|%)|0x[0-9A-Fa-f]+|ASIL-[ABCD]|NRC\s*0x[0-9A-Fa-f]+|\b(?:shall\s+not|must\s+not|shall|prohibit|forbid|immediately|never|always|within|exceeds?)\b|즉시|금지|차단|초과|미만|이상|이하|유지|반드시|불가)/gi;

  function highlightConditions(rawText) {
    const safe = escapeHtml(rawText || "");
    const hits = [];
    const html = safe.replace(CONDITION_REGEX, (m) => {
      if (hits.length < 12 && !hits.includes(m)) hits.push(m);
      return `<mark>${m}</mark>`;
    });
    return { html, hits };
  }

  // Word-level LCS Redline Diff (Draftable Compare style)
  function computeWordDiff(oldStr, newStr) {
    const a = (oldStr || "").trim().split(/\s+/).filter(Boolean);
    const b = (newStr || "").trim().split(/\s+/).filter(Boolean);
    if (!a.length && !b.length) return { leftHtml: "-", rightHtml: "-", delCount: 0, addCount: 0 };

    // Cap DP matrix size for huge texts to keep UI instant
    const MAX_TOK = 240;
    const aSlice = a.slice(0, MAX_TOK);
    const bSlice = b.slice(0, MAX_TOK);
    const m = aSlice.length;
    const n = bSlice.length;

    const dp = Array.from({ length: m + 1 }, () => new Uint16Array(n + 1));
    for (let i = m - 1; i >= 0; i--) {
      for (let j = n - 1; j >= 0; j--) {
        if (aSlice[i] === bSlice[j]) dp[i][j] = dp[i + 1][j + 1] + 1;
        else dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
      }
    }

    const leftTokens = [];
    const rightTokens = [];
    let i = 0;
    let j = 0;
    let delCount = 0;
    let addCount = 0;

    while (i < m && j < n) {
      if (aSlice[i] === bSlice[j]) {
        const esc = escapeHtml(aSlice[i]);
        leftTokens.push(esc);
        rightTokens.push(esc);
        i++;
        j++;
      } else if (dp[i + 1][j] >= dp[i][j + 1]) {
        leftTokens.push(`<span class="diff-del">${escapeHtml(aSlice[i])}</span>`);
        delCount++;
        i++;
      } else {
        rightTokens.push(`<span class="diff-add">${escapeHtml(bSlice[j])}</span>`);
        addCount++;
        j++;
      }
    }
    while (i < m) {
      leftTokens.push(`<span class="diff-del">${escapeHtml(aSlice[i])}</span>`);
      delCount++;
      i++;
    }
    while (j < n) {
      rightTokens.push(`<span class="diff-add">${escapeHtml(bSlice[j])}</span>`);
      addCount++;
      j++;
    }
    if (a.length > MAX_TOK) leftTokens.push(`<span class="badge">… +${a.length - MAX_TOK}단어</span>`);
    if (b.length > MAX_TOK) rightTokens.push(`<span class="badge">… +${b.length - MAX_TOK}단어</span>`);

    return {
      leftHtml: leftTokens.join(" "),
      rightHtml: rightTokens.join(" "),
      delCount,
      addCount,
    };
  }

  // ------------------------------------------------------------------------
  // 2. Global Application State
  // ------------------------------------------------------------------------
  const TAB_META = {
    run: { title: "사양 검토 실행", key: "1" },
    conflicts: { title: "모순 검출 · 고객 질의", key: "2" },
    diff: { title: "변경분 · 영향도", key: "3" },
    specs: { title: "사양서 · 추적표", key: "4" },
    eval: { title: "성능 검증 · 시간 분석", key: "5" },
    about: { title: "프로젝트 소개", key: "6" },
  };
  const TAB_ORDER = ["run", "conflicts", "diff", "specs", "eval", "about"];
  const LOCAL_LOGS_KEY = "vspec_human_review_logs_v1";

  const state = {
    bundle: null,
    activeData: null, // Current working dataset (BMS snapshot or live analysis result)
    baseResC: null, // Original res_c snapshot for accurate human edit diff tracking
    activeTab: "run",
    theme: localStorage.getItem("vspec_theme") || "light",
    apiHealth: { ok: false, api_configured: false, runtime: "offline", allowed_models: ["gemini-3.8-flash", "gemini-4-hydrogen"] },
    selectedModel: "gemini-3.8-flash",

    // Custom upload & inline start drawer state
    activeStartDrawer: null, // null | "upload" | "vcu" | "bms"
    uploadEcu: "Custom ECU",
    uploadV1Cards: [],
    uploadV2Cards: [],
    uploadV1Name: "",
    uploadV2Name: "",

    // Screen 2: Conflicts
    conflictViewMode: "compare", // compare | graph
    conflictFilter: "all", // all | critical | unreviewed | confirmed
    conflictQuery: "",
    selectedConflictIdx: 0,
    conflictReviews: {}, // key -> { status: "미검토"|"확정"|"오탐 제외", qa: string }

    // Screen 3: Diff
    diffViewMode: "redline", // redline | graph
    diffFilter: "MODIFIED", // ALL | MODIFIED | ADDED | DELETED | UNCHANGED
    diffQuery: "",
    diffSort: { key: "status", dir: "asc" },
    selectedDiffId: null,
    syncScroll: true,

    // Screen 4: Specs & Review Timer
    specsViewMode: "table", // table | flow
    specDocTab: "rtm", // rtm | syrs | srs | syrts | srts
    specQuery: "",
    specHoldOnly: false,
    selectedSpecRowId: null,
    selectedSpecCrsId: null,
    sampleGroup: "A", // A | B | C | ALL
    timer: {
      running: false,
      paused: false,
      startedAtIso: null,
      startMs: 0,
      pauseStartMs: 0,
      accumulatedPauseMs: 0,
      elapsedSec: 0,
      intervalId: null,
    },
    dod: {
      "상위 ID": true,
      "핵심 수치/코드": true,
      "보류 태깅": true,
      "시험 기준": true,
      "문장 품질": true,
    },
    editTypes: new Set(["문구 다듬기"]),
    reviewMemo: "",
    humanLogs: [],

    // Screen 6: 8-step AI Demo Player
    demoStep: 0,
    demoPlaying: false,
    demoTimerId: null,
  };

  // ------------------------------------------------------------------------
  // 3. Data Loading & API Health
  // ------------------------------------------------------------------------
  async function loadInitialData() {
    try {
      let data = window.__VSPEC_INLINE_DATA__ || null;
      if (!data) {
        const resp = await fetch("./data/vspec_data.json");
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        data = await resp.json();
      }
      state.bundle = data;

      // Merge human review logs (bundle + localStorage)
      const bundleLogs = Array.isArray(data.human_review_logs) ? data.human_review_logs : [];
      const localLogs = readLocalLogs();
      state.humanLogs = mergeLogs(bundleLogs, localLogs);

      activateDataset(data.bms_snapshot);
      checkApiHealth();
      renderAll();
    } catch (err) {
      document.getElementById("view-root").innerHTML = `
        <div class="card"><div class="card-body">
          <h3>데이터 번들을 불러오지 못했습니다</h3>
          <p>${escapeHtml(err.message || String(err))}</p>
        </div></div>`;
    }
  }

  function readLocalLogs() {
    try {
      const raw = localStorage.getItem(LOCAL_LOGS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function mergeLogs(baseLogs, extraLogs) {
    const map = new Map();
    for (const item of [...baseLogs, ...extraLogs]) {
      if (!item || typeof item !== "object") continue;
      const key = item.completed_at || item.started_at || JSON.stringify(item).slice(0, 60);
      map.set(key, item);
    }
    return Array.from(map.values());
  }

  async function checkApiHealth() {
    const pill = document.getElementById("api-status-pill");
    const txt = document.getElementById("api-status-text");
    if (window.location.protocol === "file:") {
      state.apiHealth = { ok: false, api_configured: false, runtime: "standalone", allowed_models: ["gemini-3.8-flash", "gemini-4-hydrogen"] };
      pill.className = "status-pill info";
      txt.textContent = "독립 HTML 모드";
      return;
    }
    try {
      const resp = await fetch("/api/health");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const h = await resp.json();
      state.apiHealth = h;
      if (h.ok && h.api_configured) {
        pill.className = "status-pill ok";
        txt.textContent = h.runtime === "local-python" ? "로컬 API 연결됨" : "실시간 API 연결됨";
      } else {
        pill.className = "status-pill warn";
        txt.textContent = "API 키 미설정 (스냅샷)";
      }
      // Also sync local review logs if served by local-python
      if (h.runtime === "local-python") {
        fetch("/api/review-log")
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => {
            if (d && Array.isArray(d.logs)) {
              state.humanLogs = mergeLogs(d.logs, readLocalLogs());
              if (state.activeTab === "eval") renderActiveView();
            }
          })
          .catch(() => {});
      }
    } catch {
      pill.className = "status-pill warn";
      txt.textContent = "스냅샷 전용 모드";
    }
  }

  function activateDataset(dataset) {
    state.activeData = deepClone(dataset);
    state.baseResC = deepClone(dataset.res_c || { summary: {}, syrs: [], srs: [], syrts: [], srts: [], rtm: [] });
    state.conflictReviews = {};
    (state.activeData.res_a?.conflicts || []).forEach((c, idx) => {
      state.conflictReviews[idx] = {
        status: "미검토",
        qa: c.customer_qa_draft || "",
      };
    });
    state.selectedConflictIdx = 0;
    const firstMod = (state.activeData.res_b?.diff_items || []).find((d) => d.status === "MODIFIED") ||
      (state.activeData.res_b?.diff_items || [])[0];
    state.selectedDiffId = firstMod ? firstMod.req_id : null;
    state.diffFilter = firstMod && firstMod.status === "MODIFIED" ? "MODIFIED" : "ALL";
    state.sampleGroup = (state.activeData.res_c?.rtm || []).length > 20 ? "A" : "ALL";
    stopTimer(true);
    updateShellBadges();
  }

  function updateShellBadges() {
    const d = state.activeData;
    if (!d) return;
    const conflictsCount = (d.res_a?.conflicts || []).length;
    const counts = d.res_b?.summary?.counts || {};
    const changedCount = (counts.MODIFIED || 0) + (counts.ADDED || 0) + (counts.DELETED || 0);
    const rtmCount = (d.res_c?.rtm || []).length;
    const ecuName = d.target_ecu || "Automotive ECU";
    const modeLabel = d.is_snapshot ? "사전 스냅샷" : `실시간 · ${d.model || ""}`;

    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(val);
    };
    setTxt("nav-badge-conflicts", conflictsCount);
    setTxt("nav-badge-diff", changedCount);
    setTxt("nav-badge-specs", rtmCount);
    setTxt("drawer-badge-conflicts", conflictsCount);
    setTxt("drawer-badge-diff", changedCount);
    setTxt("drawer-badge-specs", rtmCount);
    setTxt("topbar-ecu-badge", ecuName);
    setTxt("drawer-ecu-name", ecuName);
    setTxt("drawer-mode-pill", modeLabel);
  }

  // ------------------------------------------------------------------------
  // 4. Browser File Parser (DOCX / PDF / RST / TXT) for Upload Card
  // ------------------------------------------------------------------------
  async function parseUploadedFile(file, version) {
    const name = file.name;
    const ext = name.slice(name.lastIndexOf(".")).toLowerCase();
    let cards = [];

    if (ext === ".docx") {
      if (typeof window.JSZip === "undefined") {
        throw new Error("DOCX 파싱 라이브러리(JSZip)가 로드되지 않았습니다. 네트워크 연결을 확인하거나 .txt/.rst 파일을 업로드해 주세요.");
      }
      const zip = await window.JSZip.loadAsync(await file.arrayBuffer());
      const xmlFile = zip.file("word/document.xml");
      if (!xmlFile) throw new Error("올바른 DOCX 구조가 아닙니다.");
      const xmlText = await xmlFile.async("string");
      const doc = new DOMParser().parseFromString(xmlText, "application/xml");
      const tables = Array.from(doc.getElementsByTagName("w:tbl"));
      let seq = 1;
      for (const tbl of tables) {
        const rows = Array.from(tbl.getElementsByTagName("w:tr"));
        if (rows.length < 2) continue;
        const headerCells = Array.from(rows[0].getElementsByTagName("w:tc")).map((tc) => tc.textContent.trim());
        const h0 = (headerCells[0] || "").toLowerCase();
        if (!h0.includes("id") && !h0.includes("req") && !h0.includes("crs")) continue;
        for (let r = 1; r < rows.length; r++) {
          const vals = Array.from(rows[r].getElementsByTagName("w:tc")).map((tc) => tc.textContent.trim().replace(/\s+/g, " "));
          const reqId = vals[0] || `DOC-${seq}`;
          const title = vals[1] || reqId;
          const desc = vals[2] || vals.slice(1).join(" ");
          if (!desc) continue;
          cards.push({ req_id: reqId, source_doc: name, version, domain: inferDomainSimple(reqId + " " + title + " " + desc), title, description: desc });
          seq++;
        }
      }
      if (!cards.length) {
        const paragraphs = Array.from(doc.getElementsByTagName("w:p")).map((p) => p.textContent.trim()).filter((t) => t.length > 15);
        cards = paragraphs.slice(0, 30).map((text, idx) => ({
          req_id: `DOC-${String(idx + 1).padStart(3, "0")}`,
          source_doc: name,
          version,
          domain: inferDomainSimple(text),
          title: text.slice(0, 60),
          description: text,
        }));
      }
    } else if (ext === ".pdf") {
      if (typeof window.pdfjsLib === "undefined") {
        throw new Error("PDF 파싱 라이브러리(pdf.js)가 로드되지 않았습니다. 네트워크 연결을 확인하거나 .txt/.rst 파일을 업로드해 주세요.");
      }
      const pdf = await window.pdfjsLib.getDocument({ data: await file.arrayBuffer() }).promise;
      let fullText = "";
      for (let p = 1; p <= Math.min(pdf.numPages, 25); p++) {
        const page = await pdf.getPage(p);
        const content = await page.getTextContent();
        fullText += content.items.map((it) => it.str).join(" ") + "\n";
      }
      cards = parsePlainTextToCards(fullText, name, version);
    } else if (ext === ".rst" || ext === ".txt" || ext === ".md") {
      const text = await file.text();
      cards = parsePlainTextToCards(text, name, version);
    } else {
      throw new Error(`지원하지 않는 파일 형식입니다: ${ext} (.pdf, .docx, .rst, .txt 지원)`);
    }

    if (!cards.length) throw new Error(`${name}에서 요구사항 항목을 추출하지 못했습니다.`);
    return cards.slice(0, 30);
  }

  function parsePlainTextToCards(raw, docName, version) {
    const cards = [];
    // Match [REQ-ID] or ID: Title patterns, otherwise paragraph blocks
    const blocks = raw.split(/\n{2,}/).map((b) => b.trim()).filter((b) => b.length >= 20);
    blocks.slice(0, 30).forEach((blk, idx) => {
      const idMatch = blk.match(/^\[?([A-Z][A-Z0-9_-]{2,24})\]?[\s:：-]+([\s\S]+)/);
      const reqId = idMatch ? idMatch[1] : `REQ-${String(idx + 1).padStart(3, "0")}`;
      const body = (idMatch ? idMatch[2] : blk).replace(/\s+/g, " ").trim();
      const firstLine = body.split(/[.。\n]/)[0].slice(0, 64);
      cards.push({
        req_id: reqId,
        source_doc: docName,
        version,
        domain: inferDomainSimple(reqId + " " + body),
        title: firstLine || reqId,
        description: body,
      });
    });
    return cards;
  }

  function inferDomainSimple(text) {
    const s = (text || "").toLowerCase();
    if (/can|bus-off|heartbeat|ethernet|lin/.test(s)) return "CAN";
    if (/diag|dtc|uds|debounce|nrc/.test(s)) return "Diagnostics";
    if (/failsafe|safety|contactor|interlock|asil|차단|안전/.test(s)) return "Failsafe";
    if (/warning|경고|알림|사전/.test(s)) return "Warning";
    return "BSW";
  }

  // Live /api/analyze runner
  async function runLiveAnalyze({ targetEcu, v1Cards, v2Cards, model }) {
    if (!v2Cards || !v2Cards.length) {
      showToast("분석할 신규 사양서(v2) 항목이 없습니다.", "error");
      return;
    }
    if (v2Cards.length > 30) {
      showToast("실시간 분석은 최대 30건까지만 지원합니다.", "error");
      return;
    }
    window.VSPEC_ECU_VISUAL?.setAnalysisState?.("analyzing");
    setLoading(
      true,
      `${targetEcu} 실시간 AI 검토 실행 중`,
      "입력 요구사항 카드를 검증하고 서버 API로 실시간 분석을 요청합니다.",
      `모델: ${model} · 대상: v1 ${v1Cards.length}건 / v2 ${v2Cards.length}건`,
      1
    );
    try {
      const payload = JSON.stringify({
        target_ecu: targetEcu,
        v1_cards: v1Cards,
        v2_cards: v2Cards,
        model,
        max_items: Math.min(20, v2Cards.length),
      });
      setLoadingStage(2);
      const resp = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
      });
      const json = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(json.error || `HTTP ${resp.status} 오류`);
      }
      setLoadingStage(3, "3. 분석 완료 · 결과 반영 중", false);
      activateDataset(json);
      const hasConflicts = (json?.res_a?.conflicts || []).length > 0;
      window.VSPEC_ECU_VISUAL?.setAnalysisState?.(hasConflicts ? "conflict" : "complete");
      showToast(`${targetEcu} 실시간 검토 완료 (${json.elapsed_sec}초 · 약 ₩${json.est_cost_krw})`, "success");
      switchTab("conflicts");
    } catch (err) {
      setLoadingStage(3, "3. 오류 발생", true);
      window.VSPEC_ECU_VISUAL?.setAnalysisState?.("idle");
      showToast(`실시간 분석 실패: ${err.message}`, "error");
    } finally {
      setLoading(false);
    }
  }

  // ------------------------------------------------------------------------
  // 5. Screen 1: 사양 검토 실행
  // ------------------------------------------------------------------------
  function renderLiveVModelSvg(activeNodeId = null) {
    const nodes = [
      { id: "CRS", x: 18, y: 20, label: "CRS", sub: "고객 요구", tab: "diff" },
      { id: "SyRS", x: 74, y: 78, label: "SyRS", sub: "시스템 사양", tab: "specs", doc: "syrs" },
      { id: "SRS", x: 138, y: 136, label: "SRS", sub: "SW 사양", tab: "specs", doc: "srs" },
      { id: "SRTS", x: 266, y: 136, label: "SRTS", sub: "SW 시험", tab: "specs", doc: "srts" },
      { id: "SyRTS", x: 330, y: 78, label: "SyRTS", sub: "시스템 시험", tab: "specs", doc: "syrts" },
      { id: "RTM", x: 386, y: 20, label: "Q&A · RTM", sub: "추적 검증", tab: "conflicts" },
    ];
    const w = 96;
    const h = 42;
    return `
      <div class="vmodel-wrap">
        <svg class="vmodel-svg" viewBox="0 0 500 196" role="img" aria-label="ASPICE V-Model 추적 구조">
          <defs>
            <linearGradient id="vGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stop-color="#0055FF" />
              <stop offset="50%" stop-color="#3285FF" />
              <stop offset="100%" stop-color="#059669" />
            </linearGradient>
          </defs>
          <!-- V-Path -->
          <path id="v-main-path" class="vmodel-link" d="M 66 62 L 122 100 L 186 158 L 314 158 L 378 100 L 434 62"
            fill="none" stroke="url(#vGrad)" stroke-width="2.2" stroke-opacity="0.78" />
          <!-- Horizontal Trace Links -->
          <line class="vmodel-link" data-link="CRS-RTM" x1="114" y1="41" x2="386" y2="41" stroke="#0055FF" stroke-width="1.3" stroke-dasharray="4 4" opacity="0.5" />
          <line class="vmodel-link" data-link="SyRS-SyRTS" x1="170" y1="99" x2="330" y2="99" stroke="#3285FF" stroke-width="1.3" stroke-dasharray="4 4" opacity="0.5" />
          <line class="vmodel-link" data-link="SRS-SRTS" x1="234" y1="157" x2="266" y2="157" stroke="#059669" stroke-width="1.6" opacity="0.75" />

          <!-- RTM TRACE center badge -->
          <rect x="206" y="30" width="88" height="22" rx="11" fill="var(--bg-blue-tint)" stroke="var(--blue-border)" stroke-width="1" />
          <text x="250" y="44.5" text-anchor="middle" fill="var(--blue)" font-family="JetBrains Mono, monospace" font-size="9.5" font-weight="600">RTM TRACE</text>

          <!-- 2 Animated Tracking Pulses -->
          <circle r="3.8" fill="#0055FF">
            <animateMotion dur="4.2s" repeatCount="indefinite" path="M 66 62 L 122 100 L 186 158 L 314 158 L 378 100 L 434 62" />
          </circle>
          <circle r="3.2" fill="#059669">
            <animateMotion dur="4.2s" begin="2.1s" repeatCount="indefinite" path="M 114 41 L 386 41" />
          </circle>

          <!-- Nodes -->
          ${nodes
            .map(
              (n) => `
            <g class="vmodel-node ${activeNodeId === n.id ? "active" : ""}" data-vnode="${n.id}" data-target-tab="${n.tab}" ${n.doc ? `data-target-doc="${n.doc}"` : ""}>
              <rect x="${n.x}" y="${n.y}" width="${w}" height="${h}" rx="9" stroke-width="1.3" />
              <text class="vnode-title" x="${n.x + w / 2}" y="${n.y + 18}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700">${n.label}</text>
              <text class="vnode-sub" x="${n.x + w / 2}" y="${n.y + 32}" text-anchor="middle" font-family="Pretendard, sans-serif" font-size="9.5">${n.sub}</text>
            </g>`
            )
            .join("")}
        </svg>
      </div>
    `;
  }

  function wireVModelSvgNodes(container = document) {
    container.querySelectorAll(".vmodel-node").forEach((node) => {
      node.addEventListener("mouseenter", () => {
        const id = node.dataset.vnode;
        container.querySelectorAll(".vmodel-link").forEach((ln) => {
          if (!ln.dataset.link || ln.dataset.link.includes(id)) ln.classList.add("highlight");
        });
      });
      node.addEventListener("mouseleave", () => {
        container.querySelectorAll(".vmodel-link").forEach((ln) => ln.classList.remove("highlight"));
      });
      node.addEventListener("click", () => {
        const doc = node.dataset.targetDoc;
        if (doc) state.specDocTab = doc;
        const tab = node.dataset.targetTab;
        if (tab) switchTab(tab);
      });
    });
  }

  const NUM_UNIT_REGEX = /[-+]?\d+(?:\.\d+)?\s*(?:mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|KB|MB|℃|°C|Ω|%)/gi;

  function formatUnitSpacing(token) {
    const clean = String(token || "").trim().replace(/\s+/g, " ");
    return clean.replace(/^([-+]?\d+(?:\.\d+)?)(mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|KB|MB|Ω)$/i, "$1 $2");
  }

  function extractDistinctNumericTokens(text) {
    const matches = String(text || "").match(NUM_UNIT_REGEX) || [];
    const seen = new Set();
    const out = [];
    for (const raw of matches) {
      const norm = formatUnitSpacing(raw);
      const key = norm.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        out.push(norm);
      }
    }
    return out;
  }

  function selectRepresentativeConflict(conflicts) {
    if (!Array.isArray(conflicts) || !conflicts.length) return -1;
    // Priority 1: Critical conflict whose summary has >= 2 distinct numeric-unit values
    const idx1 = conflicts.findIndex(
      (c) => c.severity === "Critical" && extractDistinctNumericTokens(c.summary).length >= 2
    );
    if (idx1 >= 0) return idx1;
    // Priority 2: Critical conflict whose desc_a / desc_b yield >= 2 distinct numeric-unit values
    const idx2 = conflicts.findIndex((c) => {
      if (c.severity !== "Critical") return false;
      const a = extractDistinctNumericTokens(c.desc_a || c.title_a)[0];
      const b = extractDistinctNumericTokens(c.desc_b || c.title_b)[0];
      return Boolean(a && b && a.toLowerCase() !== b.toLowerCase());
    });
    if (idx2 >= 0) return idx2;
    // Priority 3: First Critical conflict
    const idx3 = conflicts.findIndex((c) => c.severity === "Critical");
    if (idx3 >= 0) return idx3;
    // Priority 4: First conflict
    return 0;
  }

  function extractConflictPairMetric(conflict) {
    if (!conflict) return "";
    const sumTokens = extractDistinctNumericTokens(conflict.summary);
    if (sumTokens.length >= 2) {
      return `${sumTokens[0]} ↔ ${sumTokens[1]}`;
    }
    const tokA = extractDistinctNumericTokens(conflict.desc_a || conflict.title_a)[0];
    const tokB = extractDistinctNumericTokens(conflict.desc_b || conflict.title_b)[0];
    if (tokA && tokB && tokA.toLowerCase() !== tokB.toLowerCase()) {
      return `${tokA} ↔ ${tokB}`;
    }
    return `${conflict.id_a || ""} ↔ ${conflict.id_b || ""}`;
  }

  function formatUrgentTitle(conflict) {
    if (!conflict) return "";
    if (conflict.id_a === "OEM-CRS-004" && conflict.id_b === "OEM-CRS-011") {
      return "셀 과전압 차단 기준 불일치";
    }
    const raw = String(conflict.summary || `${conflict.id_a} ↔ ${conflict.id_b}`)
      .replace(/\([^)]*\)/g, "")
      .replace(/\s+/g, " ")
      .trim();
    if (raw.length <= 36) return raw;
    const firstPart = raw.split(/[,.·]|으며|하여|되어/)[0].trim();
    if (firstPart.length >= 10 && firstPart.length <= 38) return firstPart;
    return `${raw.slice(0, 34).trim()}…`;
  }

  function renderInlineStartDrawer(vcuCount) {
    const mode = state.activeStartDrawer;
    if (!mode) return "";

    let bodyHtml = "";
    if (mode === "upload") {
      bodyHtml = `
        <div class="inline-drawer-info">
          <div class="start-card-meta">커스텀 업로드 · ≤30건 · PDF · DOCX · RST · TXT</div>
          <h3>내 요구사양서 분석</h3>
          <p>보유 중인 구판(v1)과 신판(v2) 문서를 브라우저에서 파싱해 실시간 검토를 실행합니다.</p>
        </div>
        <div class="inline-drawer-controls">
          <input id="input-upload-ecu" class="input" type="text" value="${escapeHtml(state.uploadEcu)}" placeholder="제어기명 (예: OBC, MCU, ADAS)" />
          <div class="upload-row">
            <label class="dropzone" id="dz-v1">
              <input id="file-v1" type="file" accept=".pdf,.docx,.rst,.txt,.md" hidden />
              <div>${state.uploadV1Name ? `v1: ${escapeHtml(state.uploadV1Name)} (${state.uploadV1Cards.length}건)` : "구판(v1) 선택"}</div>
            </label>
            <label class="dropzone" id="dz-v2">
              <input id="file-v2" type="file" accept=".pdf,.docx,.rst,.txt,.md" hidden />
              <div>${state.uploadV2Name ? `v2: ${escapeHtml(state.uploadV2Name)} (${state.uploadV2Cards.length}건)` : "신판(v2) 선택*"}</div>
            </label>
          </div>
          <button id="btn-run-upload" class="btn btn-primary" type="button" ${state.uploadV2Cards.length ? "" : "disabled"}>업로드 문서 실시간 분석</button>
        </div>
      `;
    } else if (mode === "vcu") {
      bodyHtml = `
        <div class="inline-drawer-info">
          <div class="start-card-meta">실시간 AI · VCU ${vcuCount}건 · 10~20초</div>
          <h3>실시간 AI 검토 체험 (VCU ${vcuCount}건)</h3>
          <p>미리 준비된 VCU(차량 제어기) v1→v2 요구사항 ${vcuCount}건으로 실제 Gemini API 모순 검출·변경 분석·사양서 생성을 체험합니다.</p>
        </div>
        <div class="inline-drawer-controls">
          <select id="select-live-model" class="select" aria-label="실시간 AI 모델 선택">
            <option value="gemini-3.8-flash" ${state.selectedModel === "gemini-3.8-flash" ? "selected" : ""}>gemini-3.8-flash (빠른 응답 · 저비용)</option>
            <option value="gemini-4-hydrogen" ${state.selectedModel === "gemini-4-hydrogen" ? "selected" : ""}>gemini-4-hydrogen (고정밀 추론)</option>
          </select>
          <button id="btn-run-vcu" class="btn btn-accent" type="button">VCU 실시간 AI 검토 실행</button>
        </div>
      `;
    } else if (mode === "bms") {
      bodyHtml = `
        <div class="inline-drawer-info">
          <div class="start-card-meta">사전 검증 완료 · 0초 · 비용 ₩0</div>
          <h3>EV BMS 검증 예제</h3>
          <p>AUTOSAR·foxBMS·RIT-EVT·OEM 한글 사양서 355건의 모순 13건, 전체 비교 358건 중 변경 91건(수정 6 · 신규 82 · 삭제 3), V-모델 4종 사양서 및 88건 RTM 스냅샷을 즉시 탐색합니다.</p>
        </div>
        <div class="inline-drawer-controls">
          <button id="btn-load-bms" class="btn btn-dark" type="button">EV BMS 검증 예제 열기</button>
        </div>
      `;
    }

    return `
      <section id="inline-start-drawer" class="inline-action-drawer" aria-label="작업 실행 패널">
        <div class="inline-drawer-head">
          <div class="inline-drawer-tabs" role="tablist">
            <button class="drawer-mode-tab ${mode === "upload" ? "active" : ""}" data-drawer-mode="upload" type="button" role="tab">내 문서 분석</button>
            <button class="drawer-mode-tab ${mode === "vcu" ? "active" : ""}" data-drawer-mode="vcu" type="button" role="tab">실시간 AI 체험</button>
            <button class="drawer-mode-tab ${mode === "bms" ? "active" : ""}" data-drawer-mode="bms" type="button" role="tab">EV BMS 예제</button>
          </div>
          <button id="btn-close-start-drawer" class="inline-drawer-close" type="button" aria-label="패널 닫기">×</button>
        </div>
        <div class="inline-drawer-body">
          ${bodyHtml}
        </div>
      </section>
    `;
  }

  function renderScreenRun() {
    const d = state.activeData;
    const conflicts = d.res_a?.conflicts || [];
    const criticalCount = conflicts.filter((c) => c.severity === "Critical").length;
    const diffSummary = d.res_b?.summary || {};
    const counts = diffSummary.counts || {};
    const changedTotal = (counts.MODIFIED || 0) + (counts.ADDED || 0) + (counts.DELETED || 0);
    const rtmList = d.res_c?.rtm || [];
    const holdCount = d.res_c?.summary?.hold_qa_count ?? rtmList.filter((r) => String(r.review_status || "").includes("보류")).length;

    // Representative urgent conflict (prioritizing Critical with >=2 numeric thresholds)
    const urgentIdx = selectRepresentativeConflict(conflicts);
    const urgentConflict = urgentIdx >= 0 ? conflicts[urgentIdx] : null;
    const urgentTitle = formatUrgentTitle(urgentConflict);
    const urgentMetric = extractConflictPairMetric(urgentConflict);

    // Domain distribution from diff_items
    const domainCounts = {};
    for (const item of d.res_b?.diff_items || []) {
      const dom = item.domain || "기타";
      domainCounts[dom] = (domainCounts[dom] || 0) + 1;
    }
    const domEntries = Object.entries(domainCounts).sort((a, b) => b[1] - a[1]);
    const domTotal = domEntries.reduce((acc, [, v]) => acc + v, 0) || 1;
    const domColors = ["#0055FF", "#3285FF", "#059669", "#D97706", "#64748B", "#0EA5E9"];

    const vcuCount = state.bundle?.vcu_demo?.v2_cards?.length || 7;

    return `
      <!-- Premium Apple Studio White/Blue 2-Column Hero -->
      <section class="hero-studio" aria-label="V-SPEC 워크벤치 소개">
        <div class="hero-copy">
          <h1 class="hero-title">자동차 제어기<br />요구사양서 검토</h1>
          <p class="hero-sub">한·영 고객 요구사항의 모순과 변경점을 분석하고, V-모델 기반 설계·시험 사양서와 추적표 초안을 생성합니다.</p>
          <div class="hero-cta-row">
            <button id="btn-hero-upload" class="btn btn-primary btn-pill ${state.activeStartDrawer === "upload" ? "btn-active-mode" : ""}" type="button" aria-expanded="${state.activeStartDrawer === "upload"}">내 문서 분석 ↑</button>
            <button id="btn-hero-bms" class="btn-link ${state.activeStartDrawer === "bms" ? "btn-active-mode" : ""}" type="button">BMS 예제 열기 →</button>
            <button id="btn-hero-vcu" class="btn-link btn-link-muted ${state.activeStartDrawer === "vcu" ? "btn-active-mode" : ""}" type="button" aria-expanded="${state.activeStartDrawer === "vcu"}">실시간 AI 체험</button>
          </div>
        </div>
        <div class="hero-visual-col">
          <div id="hero-ecu-mount" class="hero-ecu-mount"></div>
          <div id="hero-info-wrap" class="hero-info-wrap">
            <button id="hero-info-btn" class="hero-info-btn" type="button" aria-label="시각화 안내: V-모델 요구사항-사양 추적 흐름 시각화 · 실제 분석은 클라우드 AI 파이프라인에서 수행됩니다" aria-describedby="hero-info-popover">i</button>
            <div id="hero-info-popover" class="hero-info-popover" role="tooltip">
              V-모델 요구사항-사양 추적 흐름 시각화 · 실제 분석은 클라우드 AI 파이프라인에서 수행됩니다
            </div>
          </div>
        </div>
      </section>

      <!-- Single-Hub Inline Action Drawer (Shown on Demand) -->
      ${renderInlineStartDrawer(vcuCount)}

      <!-- Current Review Status Header + Urgent Representative Conflict Bar -->
      <div class="status-header-bar">
        <div class="status-header-left">
          <h2 class="status-header-title">현재 검토 현황</h2>
          <span class="status-header-sep" aria-hidden="true">|</span>
          <span class="status-header-ecu">${escapeHtml(d.target_ecu)}</span>
        </div>
        <span class="badge">${d.is_snapshot ? "사전 분석 스냅샷" : `실시간 분석 (${d.elapsed_sec}초)`}</span>
      </div>

      ${
        urgentConflict
          ? `
        <div class="urgent-conflict-bar" role="region" aria-label="최우선 검출 모순 요약">
          <div class="urgent-left">
            <span class="urgent-dot" aria-hidden="true"></span>
            <span class="urgent-title">${escapeHtml(urgentTitle)}</span>
            ${urgentMetric ? `<span class="urgent-sep" aria-hidden="true">|</span><span class="urgent-metric">${escapeHtml(urgentMetric)}</span>` : ""}
          </div>
          <button id="btn-urgent-conflict" class="urgent-action" data-cidx="${urgentIdx}" type="button">모순 ${conflicts.length}건 보기 →</button>
        </div>`
          : ""
      }

      <!-- 5-Column Thin-Divider Key Metrics Strip -->
      <section class="status-strip-5" aria-label="현재 검토 현황 지표">
        <button class="status-metric" data-goto="diff" type="button">
          <div class="status-metric-label"><span>검토 요구사항 (v2)</span><span>→</span></div>
          <div class="status-metric-value">${diffSummary.v2_total ?? (d.res_b?.diff_items || []).length}건</div>
          <div class="status-metric-sub">구판 v1 ${diffSummary.v1_total ?? "-"}건 대비</div>
        </button>
        <button class="status-metric" data-goto="conflicts" type="button">
          <div class="status-metric-label"><span>검출 모순 · 질의</span><span class="badge critical">치명 ${criticalCount}</span></div>
          <div class="status-metric-value">${conflicts.length}건</div>
          <div class="status-metric-sub">고객 Q&A 초안 포함</div>
        </button>
        <button class="status-metric" data-goto="diff" type="button">
          <div class="status-metric-label"><span>변경 항목 (수정·신규·삭제)</span><span>→</span></div>
          <div class="status-metric-value">${changedTotal}건</div>
          <div class="status-metric-sub">수정 ${counts.MODIFIED || 0} · 신규 ${counts.ADDED || 0} · 삭제 ${counts.DELETED || 0}</div>
        </button>
        <button class="status-metric" data-goto="specs" type="button">
          <div class="status-metric-label"><span>생성 추적표 (RTM)</span><span>→</span></div>
          <div class="status-metric-value">${rtmList.length}건</div>
          <div class="status-metric-sub">SyRS·SRS·SyRTS·SRTS 연계</div>
        </button>
        <button class="status-metric" data-goto="specs" type="button">
          <div class="status-metric-label"><span>보류 / Q&A 확인 필요</span><span>→</span></div>
          <div class="status-metric-value">${holdCount}건</div>
          <div class="status-metric-sub">치명 모순 연계 자동 태깅</div>
        </button>
      </section>

      <div class="domain-strip reveal">
        <div class="kpi-label">
          <span>요구사항 영역(Domain) 분포</span>
          <span class="mono">${domTotal}건</span>
        </div>
        <div class="domain-bar-track">
          ${domEntries
            .map(([dom, cnt], i) => {
              const pct = ((cnt / domTotal) * 100).toFixed(1);
              return `<div style="width:${pct}%;background:${domColors[i % domColors.length]}" title="${escapeHtml(dom)}: ${cnt}건 (${pct}%)"></div>`;
            })
            .join("")}
        </div>
        <div class="domain-legend">
          ${domEntries
            .map(
              ([dom, cnt], i) =>
                `<span class="domain-legend-item"><span class="domain-swatch" style="background:${domColors[i % domColors.length]}"></span>${escapeHtml(dom)} <strong>${cnt}</strong></span>`
            )
            .join("")}
        </div>
      </div>

      <!-- 5-Step Connected Workflow Strip -->
      <div class="section-header reveal">
        <div>
          <h2 class="section-title">업무 진행 흐름</h2>
          <p class="section-desc">수주 사양서 입고부터 V-모델 산출물 확정 및 실측 기록까지 5단계로 진행합니다.</p>
        </div>
      </div>
      <div class="stepper-strip reveal">
        <button class="step-node" data-goto="run" type="button">
          <div class="step-head"><span class="step-circle">1</span><span class="step-dot"></span></div>
          <div class="step-title">문서 수집 · 파싱</div>
          <div class="step-meta">PDF·DOCX·RST 정규화</div>
        </button>
        <button class="step-node" data-goto="conflicts" type="button">
          <div class="step-head"><span class="step-circle">2</span><span class="step-dot ${criticalCount ? "danger" : ""}"></span></div>
          <div class="step-title">모순 검출 · Q&A</div>
          <div class="step-meta">${conflicts.length}건 검토 · 고객 질의</div>
        </button>
        <button class="step-node" data-goto="diff" type="button">
          <div class="step-head"><span class="step-circle">3</span><span class="step-dot warn"></span></div>
          <div class="step-title">변경분 · 영향도</div>
          <div class="step-meta">Redline 비교 · Suspect 추적</div>
        </button>
        <button class="step-node" data-goto="specs" type="button">
          <div class="step-head"><span class="step-circle">4</span><span class="step-dot"></span></div>
          <div class="step-title">사양서 · 사람 검수</div>
          <div class="step-meta">인라인 편집 · 시간 측정 · XLSX</div>
        </button>
        <button class="step-node" data-goto="eval" type="button">
          <div class="step-head"><span class="step-circle">5</span><span class="step-dot"></span></div>
          <div class="step-title">성능 검증 · 보고</div>
          <div class="step-meta">교차 평가 · 실측 이력 누적</div>
        </button>
      </div>
    `;
  }

  function bindScreenRun() {
    // Mount interactive ECU / V-Model visual (Worker A module with clean fallback)
    const ecuMount = document.getElementById("hero-ecu-mount");
    if (ecuMount) {
      const d = state.activeData || {};
      const resC = d.res_c || {};
      const conflicts = d.res_a?.conflicts || [];
      const diffCounts = d.res_b?.summary?.counts || {};
      const visualCounts = {
        crs: d.res_b?.summary?.v2_total ?? (d.res_b?.diff_items || []).length,
        syrs: (resC.syrs || []).length,
        srs: (resC.srs || []).length,
        syrts: (resC.syrts || []).length,
        srts: (resC.srts || []).length,
        rtm: (resC.rtm || []).length,
        conflicts: conflicts.length,
        critical: conflicts.filter((c) => c.severity === "Critical").length,
        changed: (diffCounts.MODIFIED || 0) + (diffCounts.ADDED || 0) + (diffCounts.DELETED || 0),
      };
      const handleStageClick = (stage) => {
        const key = String(stage || "").toUpperCase();
        if (key === "CRS") {
          switchTab("diff");
        } else if (key === "SYRS") {
          state.specDocTab = "syrs";
          switchTab("specs");
        } else if (key === "SRS") {
          state.specDocTab = "srs";
          switchTab("specs");
        } else if (key === "SYRTS") {
          state.specDocTab = "syrts";
          switchTab("specs");
        } else if (key === "SRTS") {
          state.specDocTab = "srts";
          switchTab("specs");
        } else if (key === "RTM") {
          state.specDocTab = "rtm";
          switchTab("specs");
        } else if (key === "CONFLICTS" || key === "QA" || key === "Q&A") {
          switchTab("conflicts");
        } else {
          switchTab("specs");
        }
      };

      if (typeof window.VSPEC_ECU_VISUAL?.mount === "function") {
        window.VSPEC_ECU_VISUAL.mount(ecuMount, { counts: visualCounts, onStageClick: handleStageClick });
      } else {
        ecuMount.innerHTML = renderLiveVModelSvg();
        wireVModelSvgNodes(ecuMount);
      }
    }

    // Hero info tooltip click toggle
    const infoWrap = document.getElementById("hero-info-wrap");
    const infoBtn = document.getElementById("hero-info-btn");
    infoBtn?.addEventListener("click", (e) => {
      e.stopPropagation();
      infoWrap?.classList.toggle("open");
    });

    // Hero CTA buttons (Single Control Hub)
    document.getElementById("btn-hero-upload")?.addEventListener("click", () => {
      state.activeStartDrawer = state.activeStartDrawer === "upload" ? null : "upload";
      renderActiveView();
      if (state.activeStartDrawer === "upload") {
        setTimeout(() => document.getElementById("input-upload-ecu")?.focus({ preventScroll: true }), 80);
      }
    });
    document.getElementById("btn-hero-bms")?.addEventListener("click", () => {
      if (!state.bundle?.bms_snapshot) return;
      if (!state.activeData?.is_snapshot) {
        activateDataset(state.bundle.bms_snapshot);
        state.activeStartDrawer = null;
        showToast("EV BMS 사전 검증 스냅샷(355건 · 변경 91건)을 불러왔습니다.", "success");
        renderAll();
      } else {
        showToast("EV BMS 검증 예제 모순·질의 화면으로 이동합니다.", "info");
        switchTab("conflicts");
      }
    });
    document.getElementById("btn-hero-vcu")?.addEventListener("click", () => {
      state.activeStartDrawer = state.activeStartDrawer === "vcu" ? null : "vcu";
      renderActiveView();
      if (state.activeStartDrawer === "vcu") {
        setTimeout(() => document.getElementById("select-live-model")?.focus({ preventScroll: true }), 80);
      }
    });

    // Inline drawer mode switcher & close button
    document.querySelectorAll("[data-drawer-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeStartDrawer = btn.dataset.drawerMode;
        renderActiveView();
      });
    });
    document.getElementById("btn-close-start-drawer")?.addEventListener("click", () => {
      state.activeStartDrawer = null;
      renderActiveView();
    });

    // Urgent representative conflict bar CTA
    document.getElementById("btn-urgent-conflict")?.addEventListener("click", (e) => {
      const idx = Number(e.currentTarget.dataset.cidx);
      if (!Number.isNaN(idx) && idx >= 0) state.selectedConflictIdx = idx;
      switchTab("conflicts");
    });

    document.getElementById("btn-load-bms")?.addEventListener("click", () => {
      activateDataset(state.bundle.bms_snapshot);
      state.activeStartDrawer = null;
      showToast("EV BMS 사전 검증 스냅샷(355건 · 변경 91건)을 불러왔습니다.", "success");
      renderAll();
    });

    const modelSel = document.getElementById("select-live-model");
    modelSel?.addEventListener("change", (e) => {
      state.selectedModel = e.target.value;
    });

    document.getElementById("btn-run-vcu")?.addEventListener("click", () => {
      const vcu = state.bundle?.vcu_demo;
      if (!vcu) return;
      runLiveAnalyze({
        targetEcu: vcu.target_ecu,
        v1Cards: vcu.v1_cards || [],
        v2Cards: vcu.v2_cards || [],
        model: state.selectedModel,
      });
    });

    document.getElementById("input-upload-ecu")?.addEventListener("input", (e) => {
      state.uploadEcu = e.target.value;
    });

    const wireDrop = (dzId, inputId, ver) => {
      const dz = document.getElementById(dzId);
      const inp = document.getElementById(inputId);
      if (!dz || !inp) return;
      const handleFiles = async (files) => {
        const f = files && files[0];
        if (!f) return;
        try {
          const cards = await parseUploadedFile(f, ver);
          if (ver === "v1") {
            state.uploadV1Cards = cards;
            state.uploadV1Name = f.name;
          } else {
            state.uploadV2Cards = cards;
            state.uploadV2Name = f.name;
          }
          showToast(`${f.name} 파싱 완료 (${cards.length}건)`, "success");
          renderActiveView();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
      inp.addEventListener("change", (e) => handleFiles(e.target.files));
      dz.addEventListener("dragover", (e) => {
        e.preventDefault();
        dz.classList.add("dragover");
      });
      dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
      dz.addEventListener("drop", (e) => {
        e.preventDefault();
        dz.classList.remove("dragover");
        handleFiles(e.dataTransfer.files);
      });
    };
    wireDrop("dz-v1", "file-v1", "v1");
    wireDrop("dz-v2", "file-v2", "v2");

    document.getElementById("btn-run-upload")?.addEventListener("click", () => {
      runLiveAnalyze({
        targetEcu: state.uploadEcu || "Custom ECU",
        v1Cards: state.uploadV1Cards,
        v2Cards: state.uploadV2Cards,
        model: state.selectedModel,
      });
    });

    document.querySelectorAll("[data-goto]").forEach((el) => {
      el.addEventListener("click", () => switchTab(el.dataset.goto));
    });
  }

  // ------------------------------------------------------------------------
  // 6. Screen 2: 모순 검출 · 고객 질의 (Evidence-Verified SVG Links + Graph View)
  // ------------------------------------------------------------------------
  let activeConflictLinkCleanup = null;

  function unmountVisualModules() {
    if (activeConflictLinkCleanup) {
      activeConflictLinkCleanup();
      activeConflictLinkCleanup = null;
    }
    try { window.VSPEC_ECU_VISUAL?.unmount?.(); } catch {}
    try { window.VSPEC_REQ_GRAPH?.unmount?.(); } catch {}
    try { window.VSPEC_RTM_FLOW?.unmount?.(); } catch {}
  }

  function getReviewedConflictIds() {
    const conflicts = state.activeData?.res_a?.conflicts || [];
    const out = [];
    conflicts.forEach((c, idx) => {
      if (state.conflictReviews[idx]?.status && state.conflictReviews[idx].status !== "미검토") {
        if (c.id_a) out.push(c.id_a);
        if (c.id_b) out.push(c.id_b);
      }
    });
    return out;
  }

  function mountReqGraph(mountEl, initialMode, selectedId) {
    if (!mountEl) return;
    if (typeof window.VSPEC_REQ_GRAPH?.mount !== "function") {
      mountEl.innerHTML = `
        <div class="viz-fallback">
          <strong>요구사항 관계도 모듈(req_graph.js)을 준비 중입니다</strong>
          <p style="margin:0;font-size:13.5px;">목록 보기로 전환하여 모든 모순·변경분 검토 기능을 즉시 사용하실 수 있습니다.</p>
        </div>`;
      return;
    }
    window.VSPEC_REQ_GRAPH.mount(mountEl, state.activeData, {
      initialMode,
      selectedId,
      reviewedIds: getReviewedConflictIds(),
      onJumpConflict: (conflictIdxOrId) => {
        const list = state.activeData?.res_a?.conflicts || [];
        if (typeof conflictIdxOrId === "number" && conflictIdxOrId >= 0 && conflictIdxOrId < list.length) {
          state.selectedConflictIdx = conflictIdxOrId;
        } else if (typeof conflictIdxOrId === "string") {
          const found = list.findIndex((c) => c.id_a === conflictIdxOrId || c.id_b === conflictIdxOrId);
          if (found >= 0) state.selectedConflictIdx = found;
        }
        state.conflictViewMode = "compare";
        switchTab("conflicts");
      },
      onJumpDiff: (reqId) => {
        if (reqId) {
          state.selectedDiffId = reqId;
          state.diffFilter = "ALL";
        }
        state.diffViewMode = "redline";
        switchTab("diff");
      },
      onJumpSpec: (crsId, docTab = "rtm") => {
        if (crsId) state.selectedSpecCrsId = crsId;
        if (docTab) state.specDocTab = docTab;
        state.specsViewMode = "table";
        switchTab("specs");
      },
    });
  }

  const EVIDENCE_TOKEN_REGEX =
    /[-+]?\d+(?:\.\d+)?\s*(?:mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|kbps|Mbps|KB|MB|℃|°C|Ω|%)|0x[0-9A-Fa-f]+|ISO\s*\d+(?:-\d+)?|ASIL-[ABCD]|NRC\s*0x[0-9A-Fa-f]+|\b(?:STANDBY|ERROR|HVIL|Bus-Off|SecurityAccess|Freeze-frame|debounce|contactor|fuse|interlock|ISR|queue|Flash|callback|shutoff|warning)\b|퓨즈|컨택터|디바운스|인터록|차단|경고|즉시|금지|유지|중단|감쇄|복구/gi;

  function normalizeUnitFamily(token) {
    const m = String(token || "").match(/(mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|KB|MB|℃|°C|Ω|%)/i);
    if (!m) return null;
    const u = m[1].toLowerCase();
    if (u === "mv" || u === "v") return "volt";
    if (u === "ma" || u === "a") return "amp";
    if (u === "ms" || u === "us" || u === "µs" || u === "s") return "time";
    if (u === "kb" || u === "mb") return "mem";
    if (u === "℃" || u === "°c") return "temp";
    return u;
  }

  function findTokenSpan(text, token) {
    if (!text || !token) return null;
    const escaped = token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s*");
    const m = new RegExp(escaped, "i").exec(text);
    return m ? { start: m.index, end: m.index + m[0].length, matched: m[0] } : null;
  }

  function findVerifiedConflictLinks(item, textA, textB) {
    const evidence = `${item?.summary || ""} ${item?.reasoning || ""}`;
    if (!evidence.trim() || !textA || !textB) return [];

    const rawEvidenceTokens = evidence.match(EVIDENCE_TOKEN_REGEX) || [];
    const uniqueEv = [];
    const seen = new Set();
    for (const tok of rawEvidenceTokens) {
      const clean = tok.trim();
      const key = clean.toLowerCase().replace(/\s+/g, "");
      if (clean.length >= 2 && !seen.has(key)) {
        seen.add(key);
        uniqueEv.push(clean);
      }
    }

    const inA = [];
    const inB = [];
    for (const tok of uniqueEv) {
      const spA = findTokenSpan(textA, tok);
      const spB = findTokenSpan(textB, tok);
      if (spA) inA.push({ tok, span: spA, family: normalizeUnitFamily(tok), alsoOther: Boolean(spB) });
      if (spB) inB.push({ tok, span: spB, family: normalizeUnitFamily(tok), alsoOther: Boolean(spA) });
    }
    if (!inA.length || !inB.length) return [];

    const links = [];
    const usedA = new Set();
    const usedB = new Set();

    const overlaps = (span, usedSpans) =>
      usedSpans.some((u) => !(span.end <= u.start || span.start >= u.end));
    const usedSpansA = [];
    const usedSpansB = [];

    // Pass 1: Same physical unit family with differing values (e.g., 4.20V <-> 4.25V, 20ms <-> 10ms)
    for (const a of inA) {
      if (!a.family || usedA.has(a.tok.toLowerCase()) || overlaps(a.span, usedSpansA)) continue;
      const b = inB.find(
        (cand) =>
          cand.family === a.family &&
          cand.tok.toLowerCase().replace(/\s+/g, "") !== a.tok.toLowerCase().replace(/\s+/g, "") &&
          !usedB.has(cand.tok.toLowerCase()) &&
          !overlaps(cand.span, usedSpansB)
      );
      if (b) {
        links.push({ tokenA: a.tok, spanA: a.span, tokenB: b.tok, spanB: b.span });
        usedA.add(a.tok.toLowerCase());
        usedB.add(b.tok.toLowerCase());
        usedSpansA.push(a.span);
        usedSpansB.push(b.span);
        if (links.length >= 3) return links;
      }
    }

    // Pass 2: Distinct side-specific evidence tokens verified in AI summary/reasoning
    const uniqA = inA.filter((x) => !x.alsoOther && !usedA.has(x.tok.toLowerCase()));
    const uniqB = inB.filter((x) => !x.alsoOther && !usedB.has(x.tok.toLowerCase()));
    for (const a of uniqA) {
      if (overlaps(a.span, usedSpansA)) continue;
      const b = uniqB.find((cand) => !usedB.has(cand.tok.toLowerCase()) && !overlaps(cand.span, usedSpansB));
      if (b) {
        links.push({ tokenA: a.tok, spanA: a.span, tokenB: b.tok, spanB: b.span });
        usedA.add(a.tok.toLowerCase());
        usedB.add(b.tok.toLowerCase());
        usedSpansA.push(a.span);
        usedSpansB.push(b.span);
        if (links.length >= 3) break;
      }
    }

    return links;
  }

  function renderLinkedText(rawText, links, side, sevClass) {
    const text = String(rawText || "");
    const circled = ["①", "②", "③", "④", "⑤"];
    const spans = links
      .map((ln, idx) => ({ idx, span: side === "A" ? ln.spanA : ln.spanB }))
      .filter((x) => x.span)
      .sort((a, b) => a.span.start - b.span.start);

    if (!spans.length) {
      return highlightConditions(text).html;
    }

    let out = "";
    let cursor = 0;
    for (const { idx, span } of spans) {
      if (span.start < cursor) continue;
      out += highlightConditions(text.slice(cursor, span.start)).html;
      const num = circled[idx] || String(idx + 1);
      out += `<mark class="conflict-link-mark ${sevClass}" data-link-id="${idx}" data-side="${side}" tabindex="0" title="연결 근거 ${idx + 1}"><span class="conflict-link-num">${num}</span>${escapeHtml(span.matched)}</mark>`;
      cursor = span.end;
    }
    out += highlightConditions(text.slice(cursor)).html;
    return out;
  }

  function wireConflictLinkOverlay(links, sevClass) {
    const bodyEl = document.getElementById("compare-linked-body");
    const svgEl = document.getElementById("conflict-link-svg");
    const paneA = document.getElementById("conflict-pane-a");
    const paneB = document.getElementById("conflict-pane-b");
    if (!bodyEl || !svgEl || !links.length) return;

    let activeLinkId = null;

    const drawLines = () => {
      if (!bodyEl.isConnected) return;
      if (window.innerWidth <= 960) {
        svgEl.innerHTML = "";
        return;
      }
      const rootRect = bodyEl.getBoundingClientRect();
      const paneARect = paneA ? paneA.getBoundingClientRect() : rootRect;
      const paneBRect = paneB ? paneB.getBoundingClientRect() : rootRect;
      const parts = [];

      links.forEach((_, idx) => {
        const mA = bodyEl.querySelector(`mark[data-link-id="${idx}"][data-side="A"]`);
        const mB = bodyEl.querySelector(`mark[data-link-id="${idx}"][data-side="B"]`);
        if (!mA || !mB) return;
        const rA = mA.getBoundingClientRect();
        const rB = mB.getBoundingClientRect();
        // Skip if scrolled out of pane vertical viewport
        if (rA.bottom < paneARect.top + 4 || rA.top > paneARect.bottom - 4) return;
        if (rB.bottom < paneBRect.top + 4 || rB.top > paneBRect.bottom - 4) return;

        const x1 = rA.right - rootRect.left;
        const y1 = rA.top + rA.height / 2 - rootRect.top;
        const x2 = rB.left - rootRect.left;
        const y2 = rB.top + rB.height / 2 - rootRect.top;
        const midX = (x1 + x2) / 2;
        const midY = (y1 + y2) / 2;
        const cx1 = x1 + Math.max(28, (x2 - x1) * 0.36);
        const cx2 = x2 - Math.max(28, (x2 - x1) * 0.36);

        const stateCls = activeLinkId === null ? "" : activeLinkId === idx ? "active" : "dimmed";
        parts.push(
          `<path class="conflict-link-path ${sevClass} ${stateCls}" data-svg-link="${idx}" d="M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${cx1.toFixed(1)} ${y1.toFixed(1)}, ${cx2.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}" />`,
          `<circle cx="${x1.toFixed(1)}" cy="${y1.toFixed(1)}" r="3" fill="${sevClass === "critical" ? "var(--critical)" : "var(--blue)"}" opacity="${activeLinkId === null || activeLinkId === idx ? "0.9" : "0.25"}" />`,
          `<circle cx="${x2.toFixed(1)}" cy="${y2.toFixed(1)}" r="3" fill="${sevClass === "critical" ? "var(--critical)" : "var(--blue)"}" opacity="${activeLinkId === null || activeLinkId === idx ? "0.9" : "0.25"}" />`,
          `<rect class="conflict-link-badge-bg ${sevClass}" x="${(midX - 11).toFixed(1)}" y="${(midY - 9).toFixed(1)}" width="22" height="18" rx="9" opacity="${activeLinkId === null || activeLinkId === idx ? "1" : "0.35"}" />`,
          `<text class="conflict-link-badge-txt ${sevClass}" x="${midX.toFixed(1)}" y="${(midY + 3.5).toFixed(1)}" text-anchor="middle" opacity="${activeLinkId === null || activeLinkId === idx ? "1" : "0.35"}">↔</text>`
        );
      });
      svgEl.innerHTML = parts.join("");
    };

    const setHighlight = (linkId) => {
      activeLinkId = linkId;
      bodyEl.querySelectorAll("mark.conflict-link-mark").forEach((m) => {
        const id = Number(m.dataset.linkId);
        m.classList.toggle("active", linkId !== null && id === linkId);
        m.classList.toggle("dimmed", linkId !== null && id !== linkId);
      });
      drawLines();
    };

    bodyEl.querySelectorAll("mark.conflict-link-mark").forEach((m) => {
      const id = Number(m.dataset.linkId);
      m.addEventListener("mouseenter", () => setHighlight(id));
      m.addEventListener("mouseleave", () => setHighlight(null));
      m.addEventListener("focus", () => setHighlight(id));
      m.addEventListener("blur", () => setHighlight(null));
    });

    let rafId = null;
    const scheduleDraw = () => {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(drawLines);
    };

    let ro = null;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(scheduleDraw);
      ro.observe(bodyEl);
    }
    window.addEventListener("resize", scheduleDraw);
    paneA?.addEventListener("scroll", scheduleDraw, { passive: true });
    paneB?.addEventListener("scroll", scheduleDraw, { passive: true });
    scheduleDraw();

    activeConflictLinkCleanup = () => {
      if (rafId) cancelAnimationFrame(rafId);
      if (ro) ro.disconnect();
      window.removeEventListener("resize", scheduleDraw);
      paneA?.removeEventListener("scroll", scheduleDraw);
      paneB?.removeEventListener("scroll", scheduleDraw);
    };
  }

  function getFilteredConflicts() {
    const list = state.activeData?.res_a?.conflicts || [];
    const q = state.conflictQuery.trim().toLowerCase();
    return list
      .map((c, idx) => ({ ...c, _idx: idx, _rev: state.conflictReviews[idx] || { status: "미검토", qa: c.customer_qa_draft || "" } }))
      .filter((c) => {
        if (state.conflictFilter === "critical" && c.severity !== "Critical") return false;
        if (state.conflictFilter === "unreviewed" && c._rev.status !== "미검토") return false;
        if (state.conflictFilter === "confirmed" && c._rev.status !== "확정") return false;
        if (q) {
          const hay = `${c.id_a} ${c.id_b} ${c.summary} ${c.conflict_type} ${c.desc_a} ${c.desc_b}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
  }

  function renderScreenConflicts() {
    const all = state.activeData?.res_a?.conflicts || [];
    const critCnt = all.filter((c) => c.severity === "Critical").length;
    const unrevCnt = all.filter((_, i) => (state.conflictReviews[i]?.status || "미검토") === "미검토").length;
    const confCnt = all.filter((_, i) => state.conflictReviews[i]?.status === "확정").length;

    const headerHtml = `
      <div class="page-header">
        <div>
          <h1 class="page-title">모순 검출 · 고객 질의 (${all.length}건)</h1>
          <p class="page-desc">문서 간 상충 요구사항을 좌우 원문 비교로 확인하고 고객 Q&A를 확정합니다. (<kbd>J</kbd>/<kbd>K</kbd>로 항목 이동)</p>
        </div>
        <div class="view-switch" role="tablist" aria-label="모순 보기 모드">
          <button class="view-switch-btn ${state.conflictViewMode === "compare" ? "active" : ""}" data-cview="compare" type="button" role="tab">목록 · 비교 보기</button>
          <button class="view-switch-btn ${state.conflictViewMode === "graph" ? "active" : ""}" data-cview="graph" type="button" role="tab">관계도 보기</button>
        </div>
      </div>
    `;

    if (state.conflictViewMode === "graph") {
      return `${headerHtml}<div id="conflicts-graph-mount" class="viz-mount-frame"></div>`;
    }

    const filtered = getFilteredConflicts();
    let active = filtered.find((c) => c._idx === state.selectedConflictIdx) || filtered[0] || null;
    if (active) state.selectedConflictIdx = active._idx;

    let detailHtml = `<div class="card"><div class="card-body"><p style="color:var(--text-secondary)">조건에 해당하는 모순 항목이 없습니다.</p></div></div>`;
    if (active) {
      const textA = active.desc_a || active.title_a || "";
      const textB = active.desc_b || active.title_b || "";
      const hlA = highlightConditions(textA);
      const hlB = highlightConditions(textB);
      const sevClass = (active.severity || "Major").toLowerCase();
      const verifiedLinks = findVerifiedConflictLinks(active, textA, textB);
      const linkedHtmlA = renderLinkedText(textA, verifiedLinks, "A", sevClass);
      const linkedHtmlB = renderLinkedText(textB, verifiedLinks, "B", sevClass);

      detailHtml = `
        <div class="card">
          <div class="card-header">
            <div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                <span class="badge ${sevClass}">${escapeHtml(active.severity)}</span>
                <span class="badge info">${escapeHtml(active.conflict_type || "요구사항 충돌")}</span>
                <span class="badge">AI 검출 후보</span>
                ${
                  verifiedLinks.length
                    ? `<span class="badge ok">근거 연결 ${verifiedLinks.length}쌍 확인됨</span>`
                    : `<span class="badge">추상 로직 상충</span>`
                }
              </div>
              <h3 class="card-title" style="margin-top:8px;">${escapeHtml(active.id_a)} ↔ ${escapeHtml(active.id_b)}</h3>
            </div>
            <button id="btn-export-qa-xlsx" class="btn btn-sm" type="button">고객 질의서 Excel 저장</button>
          </div>
          <div class="card-body" style="display:flex;flex-direction:column;gap:16px;">
            <!-- Verified Evidence Side-by-Side Compare Frame with SVG Bezier Link Overlay -->
            <div class="compare-frame compare-linked-wrap">
              <div class="compare-linked-header">
                <div class="compare-col-head">
                  <strong class="mono">${escapeHtml(active.id_a)}</strong>
                  <span class="badge">${escapeHtml(active.doc_a || "문서 A")}</span>
                </div>
                <div class="compare-gutter-head" aria-hidden="true">↔</div>
                <div class="compare-col-head">
                  <strong class="mono">${escapeHtml(active.id_b)}</strong>
                  <span class="badge">${escapeHtml(active.doc_b || "문서 B")}</span>
                </div>
              </div>
              <div id="compare-linked-body" class="compare-linked-body">
                <div id="conflict-pane-a" class="compare-pane">
                  <div style="font-weight:700;margin-bottom:8px;">${escapeHtml(active.title_a || "")}</div>
                  <div>${linkedHtmlA}</div>
                  <div class="chip-row">${hlA.hits.map((h) => `<span class="chip">${escapeHtml(h)}</span>`).join("")}</div>
                </div>
                <div class="compare-linked-gutter" aria-hidden="true"></div>
                <div id="conflict-pane-b" class="compare-pane">
                  <div style="font-weight:700;margin-bottom:8px;">${escapeHtml(active.title_b || "")}</div>
                  <div>${linkedHtmlB}</div>
                  <div class="chip-row">${hlB.hits.map((h) => `<span class="chip">${escapeHtml(h)}</span>`).join("")}</div>
                </div>
                <svg id="conflict-link-svg" class="conflict-link-svg" aria-hidden="true"></svg>
              </div>
              ${
                verifiedLinks.length
                  ? `<div class="conflict-abstract-note"><span>강조된 상충 구절(①~)에 마우스를 올리거나 키보드 포커스 시 대응 구절과 연결선이 강조됩니다.</span><span class="mono">${verifiedLinks.map((l, i) => `①②③④⑤`[i] + " " + escapeHtml(l.tokenA) + " ↔ " + escapeHtml(l.tokenB)).join(" · ")}</span></div>`
                  : `<div class="conflict-abstract-note"><span>추상 로직 상충 · 하단 AI 판단 근거 참조 (근거가 불명확한 임의 수치 연결은 생략됨)</span></div>`
              }
            </div>

            <!-- AI Reasoning Block (Clearly marked as AI Candidate) -->
            <div class="ai-candidate-box">
              <div class="ai-candidate-head">
                <strong style="font-size:13.5px;">AI 판단 근거 · 설계 영향</strong>
                <span class="badge info">AI 검출 후보 · 엔지니어 검증 필요</span>
              </div>
              <div><strong style="font-size:13px;">충돌 요약</strong><p style="margin:3px 0 0;font-size:14px;">${escapeHtml(active.summary)}</p></div>
              <div><strong style="font-size:13px;">기술 판단 근거</strong><p style="margin:3px 0 0;font-size:13.5px;color:var(--text-secondary);">${escapeHtml(active.reasoning || "-")}</p></div>
            </div>

            <!-- Engineer Final Review & Customer Q&A Editor -->
            <div class="human-decision-box">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                <div style="display:flex;align-items:center;gap:8px;">
                  <label for="qa-editor" style="font-size:14.5px;font-weight:700;">엔지니어 최종 검토 · 고객사(OEM) 확인 질의 초안</label>
                  <span class="badge ok">엔지니어 최종 판단</span>
                </div>
                <div style="display:flex;align-items:center;gap:8px;">
                  <select id="conflict-status-select" class="select" style="width:auto;padding:6px 12px;">
                    <option value="미검토" ${active._rev.status === "미검토" ? "selected" : ""}>미검토</option>
                    <option value="확정" ${active._rev.status === "확정" ? "selected" : ""}>질의 확정</option>
                    <option value="오탐 제외" ${active._rev.status === "오탐 제외" ? "selected" : ""}>오탐 제외</option>
                  </select>
                  <button id="btn-save-conflict-review" class="btn btn-primary btn-sm" type="button">검토 상태 저장</button>
                </div>
              </div>
              <textarea id="qa-editor" class="textarea">${escapeHtml(active._rev.qa)}</textarea>
            </div>
          </div>
        </div>
      `;
    }

    return `
      ${headerHtml}
      <div class="master-detail">
        <div class="issue-list-card">
          <div class="issue-list-controls">
            <div class="pill-bar">
              <button class="filter-pill ${state.conflictFilter === "all" ? "active" : ""}" data-cfilter="all" type="button">전체 (${all.length})</button>
              <button class="filter-pill ${state.conflictFilter === "critical" ? "active" : ""}" data-cfilter="critical" type="button">치명 (${critCnt})</button>
              <button class="filter-pill ${state.conflictFilter === "unreviewed" ? "active" : ""}" data-cfilter="unreviewed" type="button">미검토 (${unrevCnt})</button>
              <button class="filter-pill ${state.conflictFilter === "confirmed" ? "active" : ""}" data-cfilter="confirmed" type="button">확정 (${confCnt})</button>
            </div>
            <input id="conflict-search" class="input" type="search" value="${escapeHtml(state.conflictQuery)}" placeholder="ID, 키워드, 수치 검색 (/)" />
          </div>
          <div class="issue-list">
            ${filtered
              .map((c) => {
                const sevCls = (c.severity || "Major").toLowerCase();
                const revBadge = c._rev.status === "확정" ? "ok" : c._rev.status === "오탐 제외" ? "unchanged" : "warn";
                return `
                  <button class="issue-row ${c._idx === state.selectedConflictIdx ? "selected" : ""}" data-cidx="${c._idx}" type="button">
                    <div class="issue-row-top">
                      <span style="display:inline-flex;align-items:center;gap:6px;">
                        <span class="sev-dot ${sevCls}"></span>
                        <span class="issue-pair">${escapeHtml(c.id_a)} ↔ ${escapeHtml(c.id_b)}</span>
                      </span>
                      <span class="badge ${revBadge}">${escapeHtml(c._rev.status)}</span>
                    </div>
                    <div class="issue-summary-preview">${escapeHtml(c.summary)}</div>
                  </button>`;
              })
              .join("") || `<div style="padding:18px;text-align:center;color:var(--text-muted);font-size:13px;">검색 결과가 없습니다.</div>`}
          </div>
        </div>
        <div>${detailHtml}</div>
      </div>
    `;
  }

  function bindScreenConflicts() {
    document.querySelectorAll("[data-cview]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.conflictViewMode = btn.dataset.cview;
        renderActiveView();
      });
    });

    if (state.conflictViewMode === "graph") {
      const activeC = (state.activeData?.res_a?.conflicts || [])[state.selectedConflictIdx];
      mountReqGraph(document.getElementById("conflicts-graph-mount"), "conflicts", activeC?.id_a || null);
      return;
    }

    document.querySelectorAll("[data-cfilter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.conflictFilter = btn.dataset.cfilter;
        renderActiveView();
      });
    });
    const search = document.getElementById("conflict-search");
    search?.addEventListener("input", (e) => {
      state.conflictQuery = e.target.value;
      renderActiveView();
      const el = document.getElementById("conflict-search");
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });
    document.querySelectorAll("[data-cidx]").forEach((row) => {
      row.addEventListener("click", () => {
        state.selectedConflictIdx = Number(row.dataset.cidx);
        renderActiveView();
      });
    });
    document.getElementById("btn-save-conflict-review")?.addEventListener("click", () => {
      const idx = state.selectedConflictIdx;
      const status = document.getElementById("conflict-status-select")?.value || "미검토";
      const qa = document.getElementById("qa-editor")?.value || "";
      state.conflictReviews[idx] = { status, qa };
      if (state.activeData?.res_a?.conflicts?.[idx]) {
        state.activeData.res_a.conflicts[idx].customer_qa_draft = qa;
      }
      showToast(`검토 상태("${status}")가 저장되었습니다.`, "success");
      renderActiveView();
    });
    document.getElementById("btn-export-qa-xlsx")?.addEventListener("click", exportIntegratedExcel);

    // Wire verified SVG Bezier link overlay
    const filtered = getFilteredConflicts();
    const active = filtered.find((c) => c._idx === state.selectedConflictIdx) || filtered[0] || null;
    if (active) {
      const links = findVerifiedConflictLinks(active, active.desc_a || active.title_a || "", active.desc_b || active.title_b || "");
      wireConflictLinkOverlay(links, (active.severity || "Major").toLowerCase());
    }
  }

  // ------------------------------------------------------------------------
  // 7. Screen 3: 변경분 · 영향도 (Draftable Redline + Jama Suspect-Link)
  // ------------------------------------------------------------------------
  function getFilteredDiffs() {
    const items = state.activeData?.res_b?.diff_items || [];
    const q = state.diffQuery.trim().toLowerCase();
    const list = items.filter((d) => {
      if (state.diffFilter !== "ALL" && d.status !== state.diffFilter) return false;
      if (q) {
        const hay = `${d.req_id} ${d.domain} ${d.title} ${d.change_summary} ${d.source_doc}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    const { key, dir } = state.diffSort;
    const mul = dir === "asc" ? 1 : -1;
    list.sort((a, b) => String(a[key] || "").localeCompare(String(b[key] || "")) * mul);
    return list;
  }

  function renderScreenDiff() {
    const items = state.activeData?.res_b?.diff_items || [];
    const counts = { ALL: items.length, MODIFIED: 0, ADDED: 0, DELETED: 0, UNCHANGED: 0 };
    items.forEach((d) => {
      if (counts[d.status] !== undefined) counts[d.status]++;
    });

    const filtered = getFilteredDiffs();
    let active = filtered.find((d) => d.req_id === state.selectedDiffId) || filtered[0] || null;
    if (active) state.selectedDiffId = active.req_id;

    // Build Redline + Suspect-Link detail
    let redlineHtml = "";
    if (active) {
      const v1Text = active.v1_desc || active.v1_excerpt || (active.status === "ADDED" ? "(구판 v1에 없음)" : "");
      const v2Text = active.v2_desc || active.v2_excerpt || (active.status === "DELETED" ? "(신판 v2에서 삭제됨)" : active.v1_desc || "");
      const diffRes =
        active.status === "MODIFIED"
          ? computeWordDiff(v1Text, v2Text)
          : active.status === "ADDED"
          ? { leftHtml: `<span style="color:var(--text-muted)">(신규 항목)</span>`, rightHtml: `<span class="diff-add">${escapeHtml(v2Text)}</span>`, delCount: 0, addCount: v2Text.split(/\s+/).filter(Boolean).length }
          : active.status === "DELETED"
          ? { leftHtml: `<span class="diff-del">${escapeHtml(v1Text)}</span>`, rightHtml: `<span style="color:var(--text-muted)">(삭제됨)</span>`, delCount: v1Text.split(/\s+/).filter(Boolean).length, addCount: 0 }
          : { leftHtml: escapeHtml(v1Text), rightHtml: escapeHtml(v2Text || v1Text), delCount: 0, addCount: 0 };

      // Jama Suspect-Link Chain lookup
      const rtmMatch = (state.activeData?.res_c?.rtm || []).find((r) => r.crs_id === active.req_id);
      const isSuspect = active.status === "MODIFIED" || active.status === "ADDED";

      redlineHtml = `
        <div class="card" style="margin-top:16px;">
          <div class="card-header">
            <div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                <span class="badge ${active.status.toLowerCase()}">${escapeHtml(active.status)}</span>
                <span class="mono" style="font-weight:700;">${escapeHtml(active.req_id)}</span>
                <span class="badge">삭제 -${diffRes.delCount}단어</span>
                <span class="badge added">추가 +${diffRes.addCount}단어</span>
              </div>
              <p class="card-subtitle" style="margin-top:4px;">${escapeHtml(active.change_summary || "")}</p>
            </div>
            <label class="check-pill">
              <input id="toggle-sync-scroll" type="checkbox" ${state.syncScroll ? "checked" : ""} />
              <span>동기 스크롤 잠금</span>
            </label>
          </div>
          <div class="card-body" style="display:flex;flex-direction:column;gap:14px;">
            <div class="compare-frame">
              <div class="compare-header">
                <div class="compare-col-head"><strong>구판 (v1)</strong><span class="badge">${escapeHtml(active.v1_title || active.title || "-")}</span></div>
                <div class="compare-col-head"><strong>신판 (v2)</strong><span class="badge">${escapeHtml(active.v2_title || active.title || "-")}</span></div>
              </div>
              <div class="compare-body">
                <div id="redline-left" class="compare-pane">${diffRes.leftHtml}</div>
                <div id="redline-right" class="compare-pane">${diffRes.rightHtml}</div>
              </div>
            </div>

            <!-- Jama Suspect-Link Traceability Chain -->
            <div>
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
                <strong style="font-size:13px;">하위 사양서 영향 추적 체인 (Suspect-Link)</strong>
                ${isSuspect ? `<span class="badge suspect">영향 검토 필요 (Suspect)</span>` : `<span class="badge ok">변경 영향 없음</span>`}
              </div>
              <div class="trace-chain">
                <div class="trace-node ${isSuspect ? "suspect" : ""}">
                  <div class="trace-node-kind">CRS (고객 요구)</div>
                  <div class="trace-node-id">${escapeHtml(active.req_id)}</div>
                </div>
                <span class="trace-arrow">→</span>
                <div class="trace-node ${isSuspect && rtmMatch ? "suspect" : ""}">
                  <div class="trace-node-kind">SyRS (시스템 사양)</div>
                  <div class="trace-node-id">${escapeHtml(rtmMatch?.syrs_id || "미생성(유지/삭제)")}</div>
                </div>
                <span class="trace-arrow">→</span>
                <div class="trace-node ${isSuspect && rtmMatch ? "suspect" : ""}">
                  <div class="trace-node-kind">SRS (SW 사양)</div>
                  <div class="trace-node-id">${escapeHtml(rtmMatch?.srs_id || "-")}</div>
                </div>
                <span class="trace-arrow">→</span>
                <div class="trace-node ${isSuspect && rtmMatch ? "suspect" : ""}">
                  <div class="trace-node-kind">SyRTS (시스템 시험)</div>
                  <div class="trace-node-id">${escapeHtml(rtmMatch?.syrts_id || "-")}</div>
                </div>
                <span class="trace-arrow">→</span>
                <div class="trace-node ${isSuspect && rtmMatch ? "suspect" : ""}">
                  <div class="trace-node-kind">SRTS (SW 시험)</div>
                  <div class="trace-node-id">${escapeHtml(Array.isArray(rtmMatch?.srts_ids) ? rtmMatch.srts_ids.join(", ") : rtmMatch?.srts_ids || "-")}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    const srsImpacts = state.activeData?.res_b?.srs_impacts || [];
    const changedCnt = counts.MODIFIED + counts.ADDED + counts.DELETED;

    const headerHtml = `
      <div class="page-header">
        <div>
          <h1 class="page-title">변경분 · 영향도 분석 (비교 ${items.length}건 · 변경 ${changedCnt}건)</h1>
          <p class="page-desc">행 클릭 시 아래에서 구판(v1)↔신판(v2) Redline 비교와 하위 사양서 Suspect-Link 체인을 확인합니다.</p>
        </div>
        <div class="view-switch" role="tablist" aria-label="변경분 보기 모드">
          <button class="view-switch-btn ${state.diffViewMode === "redline" ? "active" : ""}" data-dview="redline" type="button" role="tab">목록 · Redline 보기</button>
          <button class="view-switch-btn ${state.diffViewMode === "graph" ? "active" : ""}" data-dview="graph" type="button" role="tab">관계도 보기</button>
        </div>
      </div>
    `;

    if (state.diffViewMode === "graph") {
      return `${headerHtml}<div id="diff-graph-mount" class="viz-mount-frame"></div>`;
    }

    return `
      ${headerHtml}

      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
        <div class="pill-bar">
          ${[
            ["ALL", "전체"],
            ["MODIFIED", "수정"],
            ["ADDED", "신규"],
            ["DELETED", "삭제"],
            ["UNCHANGED", "유지"],
          ]
            .map(
              ([k, lbl]) =>
                `<button class="filter-pill ${state.diffFilter === k ? "active" : ""}" data-dfilter="${k}" type="button">${lbl} (${counts[k]})</button>`
            )
            .join("")}
        </div>
        <input id="diff-search" class="input" style="max-width:280px;" type="search" value="${escapeHtml(state.diffQuery)}" placeholder="요구사항 ID · 제목 · 요약 검색 (/)" />
      </div>

      <div class="table-wrap" style="max-height:280px;overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr>
              <th data-dsort="req_id" style="cursor:pointer;">요구사항 ID</th>
              <th data-dsort="status" style="cursor:pointer;">변경 상태</th>
              <th data-dsort="domain" style="cursor:pointer;">영역</th>
              <th>제목</th>
              <th>변경 요약</th>
            </tr>
          </thead>
          <tbody>
            ${filtered
              .slice(0, 150)
              .map(
                (d) => `
              <tr class="${d.req_id === state.selectedDiffId ? "selected" : ""}" data-did="${escapeHtml(d.req_id)}" style="cursor:pointer;">
                <td class="mono" style="font-weight:600;white-space:nowrap;">${escapeHtml(d.req_id)}</td>
                <td><span class="badge ${d.status.toLowerCase()}">${escapeHtml(d.status)}</span></td>
                <td>${escapeHtml(d.domain || "-")}</td>
                <td>${escapeHtml(d.title || "-")}</td>
                <td style="color:var(--text-secondary);">${escapeHtml(d.change_summary || "-")}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
      ${filtered.length > 150 ? `<p style="font-size:12px;color:var(--text-muted);margin:6px 0 0;">성능을 위해 상위 150건을 표시 중입니다 (검색어로 좁혀 보세요).</p>` : ""}

      ${redlineHtml}

      ${
        srsImpacts.length
          ? `
        <div class="section-header reveal">
          <div>
            <h3 class="section-title">기준 SRS 영향도 분석 (${srsImpacts.length}건)</h3>
            <p class="section-desc">변경된 상위 CRS가 기존 기준 SRS 항목에 미치는 수정 영향입니다.</p>
          </div>
        </div>
        <div class="table-wrap reveal">
          <table class="data-table">
            <thead><tr><th>변경 CRS ID</th><th>상태</th><th>영향 SRS ID</th><th>조치</th><th>변경 요약</th></tr></thead>
            <tbody>
              ${srsImpacts
                .map(
                  (imp) => `
                <tr>
                  <td class="mono" style="font-weight:600;">${escapeHtml(imp.crs_id)}</td>
                  <td><span class="badge modified">${escapeHtml(imp.diff_status)}</span></td>
                  <td class="mono">${escapeHtml((imp.impacted_srs_ids || []).join(", "))}</td>
                  <td><span class="badge suspect">${escapeHtml(imp.action || "Modify")}</span></td>
                  <td>${escapeHtml(imp.change_summary || "")}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`
          : ""
      }
    `;
  }

  function bindScreenDiff() {
    document.querySelectorAll("[data-dview]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.diffViewMode = btn.dataset.dview;
        renderActiveView();
      });
    });

    if (state.diffViewMode === "graph") {
      mountReqGraph(document.getElementById("diff-graph-mount"), "diff", state.selectedDiffId || null);
      return;
    }

    document.querySelectorAll("[data-dfilter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.diffFilter = btn.dataset.dfilter;
        renderActiveView();
      });
    });
    const search = document.getElementById("diff-search");
    search?.addEventListener("input", (e) => {
      state.diffQuery = e.target.value;
      renderActiveView();
      const el = document.getElementById("diff-search");
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });
    document.querySelectorAll("[data-dsort]").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.dsort;
        state.diffSort = { key: k, dir: state.diffSort.key === k && state.diffSort.dir === "asc" ? "desc" : "asc" };
        renderActiveView();
      });
    });
    document.querySelectorAll("[data-did]").forEach((tr) => {
      tr.addEventListener("click", () => {
        state.selectedDiffId = tr.dataset.did;
        renderActiveView();
      });
    });
    document.getElementById("toggle-sync-scroll")?.addEventListener("change", (e) => {
      state.syncScroll = e.target.checked;
    });
    const leftPane = document.getElementById("redline-left");
    const rightPane = document.getElementById("redline-right");
    if (leftPane && rightPane) {
      let lock = false;
      leftPane.addEventListener("scroll", () => {
        if (!state.syncScroll || lock) return;
        lock = true;
        rightPane.scrollTop = leftPane.scrollTop;
        lock = false;
      });
      rightPane.addEventListener("scroll", () => {
        if (!state.syncScroll || lock) return;
        lock = true;
        leftPane.scrollTop = rightPane.scrollTop;
        lock = false;
      });
    }
  }

  // ------------------------------------------------------------------------
  // 8. Screen 4: 사양서 · 추적표 (3-Group Timer + Inline Table + XLSX Export)
  // ------------------------------------------------------------------------
  function getSampleCrsIds(groupKey) {
    const rtm = state.activeData?.res_c?.rtm || [];
    const allIds = rtm.map((r) => r.crs_id);
    if (groupKey === "ALL") return allIds;
    if (groupKey === "A") {
      const oem = allIds.filter((id) => id.startsWith("OEM-")).slice(0, 5);
      return oem.length ? oem : allIds.slice(0, 5);
    }
    if (groupKey === "B") {
      const auto = allIds.filter((id) => id.startsWith("RS_") || id.startsWith("SRS_")).slice(0, 5);
      return auto.length ? auto : allIds.slice(5, 10);
    }
    if (groupKey === "C") {
      const hard = rtm
        .filter((r) => (r.crs_id.startsWith("FOX-") || r.crs_id.startsWith("RIT-")) && (String(r.review_status || "").includes("보류") || String(r.review_status || "").includes("주의")))
        .map((r) => r.crs_id)
        .slice(0, 5);
      return hard.length ? hard : allIds.slice(10, 15);
    }
    return allIds;
  }

  function computeHumanEditDiff(targetCrsIds) {
    const targetSet = new Set(targetCrsIds);
    const tables = ["rtm", "syrs", "srs", "syrts", "srts"];
    let totalRows = 0;
    let editedRows = 0;
    let totalCells = 0;
    let editedCells = 0;
    let totalChars = 0;
    let diffChars = 0;
    const changes = [];

    for (const tbl of tables) {
      const origRows = state.baseResC?.[tbl] || [];
      const currRows = state.activeData?.res_c?.[tbl] || [];
      currRows.forEach((row, idx) => {
        const cid = tbl === "rtm" ? row.crs_id : row.parent_crs_id;
        if (!targetSet.has(cid)) return;
        const orig = origRows[idx] || {};
        totalRows++;
        let rowEdited = false;
        const rowId = row.req_id || row.test_id || row.crs_id || String(idx);
        Object.keys(row).forEach((field) => {
          const v0 = Array.isArray(orig[field]) ? orig[field].join(", ") : String(orig[field] ?? "");
          const v1 = Array.isArray(row[field]) ? row[field].join(", ") : String(row[field] ?? "");
          totalCells++;
          totalChars += Math.max(v0.length, 1);
          if (v0 !== v1) {
            rowEdited = true;
            editedCells++;
            diffChars += Math.abs(v1.length - v0.length) + (v0 !== v1 ? Math.min(v0.length, v1.length, 12) : 0);
            changes.push({ table: tbl, row_id: rowId, crs_id: cid, field, before: v0, after: v1 });
          }
        });
        if (rowEdited) editedRows++;
      });
    }

    return {
      reviewed_crs_count: targetCrsIds.length,
      total_rows: totalRows,
      edited_rows: editedRows,
      total_cells: totalCells,
      edited_cells: editedCells,
      cell_edit_rate_pct: totalCells ? Math.round((editedCells / totalCells) * 10000) / 100 : 0,
      char_edit_rate_pct: totalChars ? Math.min(100, Math.round((diffChars / totalChars) * 10000) / 100) : 0,
      changes,
    };
  }

  function startTimer() {
    if (state.timer.running) return;
    state.timer.running = true;
    state.timer.paused = false;
    state.timer.startedAtIso = isoNowKst();
    state.timer.startMs = Date.now();
    state.timer.accumulatedPauseMs = 0;
    state.timer.elapsedSec = 0;
    state.timer.intervalId = setInterval(() => {
      if (!state.timer.paused) {
        state.timer.elapsedSec = (Date.now() - state.timer.startMs - state.timer.accumulatedPauseMs) / 1000;
        const formatted = formatSec(state.timer.elapsedSec);
        const clk = document.getElementById("timer-clock-display");
        if (clk) clk.textContent = formatted;
        const stickyClk = document.getElementById("sticky-timer-clock");
        if (stickyClk) stickyClk.textContent = formatted;
      }
    }, 500);
    renderActiveView();
  }

  function togglePauseTimer() {
    if (!state.timer.running) return;
    if (!state.timer.paused) {
      state.timer.paused = true;
      state.timer.pauseStartMs = Date.now();
    } else {
      state.timer.paused = false;
      state.timer.accumulatedPauseMs += Date.now() - state.timer.pauseStartMs;
    }
    renderActiveView();
  }

  function stopTimer(silent = false) {
    if (state.timer.intervalId) clearInterval(state.timer.intervalId);
    state.timer.running = false;
    state.timer.paused = false;
    state.timer.intervalId = null;
    state.timer.elapsedSec = 0;
    if (!silent) renderActiveView();
  }

  async function saveHumanReviewLog() {
    const targetCrsIds = getSampleCrsIds(state.sampleGroup);
    const diffStats = computeHumanEditDiff(targetCrsIds);
    const humanSec = state.timer.running
      ? Math.round(((Date.now() - state.timer.startMs - state.timer.accumulatedPauseMs - (state.timer.paused ? Date.now() - state.timer.pauseStartMs : 0)) / 1000) * 1000) / 1000
      : Math.round(state.timer.elapsedSec * 1000) / 1000;

    const totalCrs = (state.activeData?.res_c?.rtm || []).length || 88;
    const aiTotalSec = state.activeData?.is_snapshot ? 144.6 : state.activeData?.elapsed_sec || 18.0;
    const aiSecScope = Math.round((aiTotalSec * (targetCrsIds.length / Math.max(totalCrs, 1))) * 1000) / 1000;
    const aiPlusHumanSec = Math.round((aiSecScope + humanSec) * 1000) / 1000;
    const perCrsMin = Math.round((aiPlusHumanSec / 60 / Math.max(targetCrsIds.length, 1)) * 100) / 100;
    const manualLowMin = targetCrsIds.length * 20;
    const manualHighMin = targetCrsIds.length * 40;

    const entry = {
      started_at: state.timer.startedAtIso || isoNowKst(),
      completed_at: isoNowKst(),
      sample_group: state.sampleGroup,
      target_crs_ids: targetCrsIds,
      target_ecu: state.activeData?.target_ecu || "EV High-Voltage BMS",
      ai_sec_for_scope: aiSecScope,
      ai_source: state.activeData?.is_snapshot ? "EV BMS 평가 기록" : "실시간 Gemini 분석",
      ai_total_sec: aiTotalSec,
      total_crs: totalCrs,
      low: 20.0,
      high: 40.0,
      sample: state.sampleGroup !== "ALL",
      dod: { ...state.dod },
      types: Array.from(state.editTypes),
      memo: state.reviewMemo,
      diff: diffStats,
      time: {
        ai_gen_sec: aiSecScope,
        human_review_edit_sec: humanSec,
        ai_plus_human_sec: aiPlusHumanSec,
        per_crs_ai_plus_human_min: perCrsMin,
        baseline_label: "문헌/업계 기준 범위 (20~40분/건 · V-모델 4종 사양서+RTM 수작업)",
        manual_low_min: manualLowMin,
        time_reduction_low_pct: Math.round((1 - aiPlusHumanSec / 60 / Math.max(manualLowMin, 1)) * 1000) / 10,
        manual_high_min: manualHighMin,
        time_reduction_high_pct: Math.round((1 - aiPlusHumanSec / 60 / Math.max(manualHighMin, 1)) * 1000) / 10,
      },
    };

    let savedServer = false;
    if (window.location.protocol !== "file:") {
      try {
        const resp = await fetch("/api/review-log", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(entry),
        });
        if (resp.ok) {
          const data = await resp.json();
          if (Array.isArray(data.logs)) state.humanLogs = mergeLogs(data.logs, readLocalLogs());
          savedServer = true;
        }
      } catch {
        // Fallback to localStorage below
      }
    }

    const updatedLocal = mergeLogs(readLocalLogs(), [entry]);
    try {
      localStorage.setItem(LOCAL_LOGS_KEY, JSON.stringify(updatedLocal));
    } catch {}
    state.humanLogs = mergeLogs(state.humanLogs, [entry]);
    stopTimer(true);

    showToast(
      savedServer
        ? `검수 실측 저장 완료 (eval/human_review_log.json 영구 기록 · ${formatSec(humanSec)})`
        : `브라우저 저장 완료 (${formatSec(humanSec)}) — JSON 다운로드로 백업할 수 있습니다.`,
      "success"
    );
    renderActiveView();
  }

  function exportIntegratedExcel() {
    const resC = state.activeData?.res_c || {};
    const conflicts = (state.activeData?.res_a?.conflicts || []).map((c, i) => ({
      ID_A: c.id_a,
      ID_B: c.id_b,
      심각도: c.severity,
      유형: c.conflict_type,
      요약: c.summary,
      검토상태: state.conflictReviews[i]?.status || "미검토",
      고객질의: state.conflictReviews[i]?.qa || c.customer_qa_draft || "",
    }));

    const normalizeRows = (rows) =>
      (rows || []).map((r) => {
        const out = {};
        Object.keys(r).forEach((k) => {
          out[k] = Array.isArray(r[k]) ? r[k].join(", ") : r[k];
        });
        return out;
      });

    if (typeof window.XLSX !== "undefined") {
      const wb = window.XLSX.utils.book_new();
      const sheets = [
        ["RTM", normalizeRows(resC.rtm)],
        ["SyRS", normalizeRows(resC.syrs)],
        ["SRS", normalizeRows(resC.srs)],
        ["SyRTS", normalizeRows(resC.syrts)],
        ["SRTS", normalizeRows(resC.srts)],
        ["Customer_QA", conflicts],
      ];
      sheets.forEach(([name, rows]) => {
        const ws = window.XLSX.utils.json_to_sheet(rows.length ? rows : [{ 안내: "데이터 없음" }]);
        window.XLSX.utils.book_append_sheet(wb, ws, name);
      });
      const ecuSlug = (state.activeData?.target_ecu || "VSPEC").replace(/[^A-Za-z0-9_-]+/g, "_");
      window.XLSX.writeFile(wb, `${ecuSlug}_VModel_Package.xlsx`);
      showToast("통합 6시트 Excel(.xlsx) 파일을 다운로드했습니다.", "success");
    } else {
      // Offline CSV fallback
      const rows = normalizeRows(resC.rtm || []);
      const headers = rows[0] ? Object.keys(rows[0]) : ["crs_id"];
      const csv = [
        headers.join(","),
        ...rows.map((r) => headers.map((h) => `"${String(r[h] ?? "").replace(/"/g, '""')}"`).join(",")),
      ].join("\n");
      downloadBlob("\uFEFF" + csv, "VSPEC_RTM_Export.csv", "text/csv;charset=utf-8");
      showToast("오프라인 모드: RTM CSV 파일로 내보냈습니다.", "info");
    }
  }

  function downloadBlob(content, filename, mime) {
    const blob = content instanceof Blob ? content : new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function escapeXml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  const SPEC_DOCX_META = {
    syrs: { code: "SyRS", title: "시스템 요구사양서 (SyRS)" },
    srs: { code: "SRS", title: "소프트웨어 요구사양서 (SRS)" },
    syrts: { code: "SyRTS", title: "시스템 시험사양서 (SyRTS)" },
    srts: { code: "SRTS", title: "소프트웨어 시험사양서 (SRTS)" },
  };

  const REVIEW_STATUS_OPTIONS = [
    "초안 생성 완료",
    "[보류 / 고객 Q&A 확인 필요]",
    "[주의 / Q&A 검토 권장]",
    "검토 완료",
    "승인 완료",
  ];

  function getReviewStatusTone(val) {
    const s = String(val || "");
    if (s.includes("보류")) return "hold";
    if (s.includes("주의")) return "warn";
    if (s.includes("검토 완료") || s.includes("승인 완료")) return "done";
    return "draft";
  }

  async function exportSpecDocx(specKey) {
    const meta = SPEC_DOCX_META[specKey];
    const cols = DOC_COLUMNS[specKey];
    if (!meta || !cols) return;

    const rows = state.activeData?.res_c?.[specKey] || [];
    const ecuName = state.activeData?.target_ecu || "Automotive ECU";
    const safeEcu = ecuName.replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "") || "VSPEC";
    const createdAt = isoNowKst().slice(0, 19).replace("T", " ") + " KST";
    const docTitle = `V-SPEC ${meta.title} — ${ecuName}`;

    // Offline fallback if JSZip is unavailable
    if (typeof window.JSZip === "undefined") {
      const htmlDoc = `<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><style>
        body{font-family:"Malgun Gothic","맑은 고딕",sans-serif;font-size:10pt;color:#101114;}
        h1{color:#1E3A5F;font-size:16pt;margin-bottom:4px;}
        .meta{color:#525866;font-size:9.5pt;margin-bottom:14px;}
        table{border-collapse:collapse;width:100%;}
        th{background:#1E3A5F;color:#ffffff;font-weight:bold;border:1px solid #CBD5E1;padding:6px 8px;text-align:left;}
        td{border:1px solid #CBD5E1;padding:6px 8px;vertical-align:top;}
      </style></head><body>
        <h1>${escapeHtml(docTitle)}</h1>
        <div class="meta">생성 시각: ${escapeHtml(createdAt)} · 총 ${rows.length}건</div>
        <table><thead><tr>${cols.map((c) => `<th>${escapeHtml(c.label)}</th>`).join("")}</tr></thead>
        <tbody>${
          rows.length
            ? rows
                .map(
                  (r) =>
                    `<tr>${cols
                      .map((c) => {
                        const v = Array.isArray(r[c.key]) ? r[c.key].join(", ") : String(r[c.key] ?? "");
                        return `<td>${escapeHtml(v)}</td>`;
                      })
                      .join("")}</tr>`
                )
                .join("")
            : `<tr><td colspan="${cols.length}">데이터 없음</td></tr>`
        }</tbody></table></body></html>`;
      downloadBlob("\uFEFF" + htmlDoc, `${safeEcu}_${meta.code}_v2.0.doc`, "application/msword;charset=utf-8");
      showToast(`오프라인 모드: ${meta.code} Word 호환(.doc) 파일을 다운로드했습니다.`, "info");
      return;
    }

    const makeRuns = (text, opts = {}) => {
      const lines = String(text ?? "").split(/\r?\n/);
      const rPrParts = [
        `<w:rFonts w:ascii="Malgun Gothic" w:hAnsi="Malgun Gothic" w:eastAsia="맑은 고딕" w:cs="Malgun Gothic"/>`,
      ];
      if (opts.bold) rPrParts.push("<w:b/>");
      if (opts.color) rPrParts.push(`<w:color w:val="${opts.color}"/>`);
      if (opts.sz) rPrParts.push(`<w:sz w:val="${opts.sz}"/><w:szCs w:val="${opts.sz}"/>`);
      const rPr = `<w:rPr>${rPrParts.join("")}</w:rPr>`;
      return lines
        .map(
          (line, idx) =>
            `<w:r>${rPr}${idx > 0 ? "<w:br/>" : ""}<w:t xml:space="preserve">${escapeXml(line)}</w:t></w:r>`
        )
        .join("");
    };

    const makeCell = (text, isHeader = false, shade = null) => {
      const shd = isHeader
        ? `<w:shd w:val="clear" w:color="auto" w:fill="1E3A5F"/>`
        : shade
        ? `<w:shd w:val="clear" w:color="auto" w:fill="${shade}"/>`
        : "";
      const tcMar = `<w:tcMar><w:top w:w="90" w:type="dxa"/><w:bottom w:w="90" w:type="dxa"/><w:left w:w="120" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tcMar>`;
      return `<w:tc><w:tcPr>${shd}${tcMar}<w:vAlign w:val="top"/></w:tcPr><w:p><w:pPr><w:spacing w:before="20" w:after="20" w:line="260" w:lineRule="auto"/></w:pPr>${makeRuns(
        text,
        isHeader ? { bold: true, color: "FFFFFF", sz: 19 } : { color: "101114", sz: 18 }
      )}</w:p></w:tc>`;
    };

    const headerRowXml = `<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>${cols
      .map((c) => makeCell(c.label, true))
      .join("")}</w:tr>`;

    const bodyRowsXml = rows.length
      ? rows
          .map((r, rIdx) => {
            const shade = rIdx % 2 === 1 ? "F8FAFC" : null;
            const cellsXml = cols
              .map((c) => {
                const v = Array.isArray(r[c.key]) ? r[c.key].join(", ") : String(r[c.key] ?? "");
                return makeCell(v, false, shade);
              })
              .join("");
            return `<w:tr><w:trPr><w:cantSplit/></w:trPr>${cellsXml}</w:tr>`;
          })
          .join("")
      : `<w:tr>${makeCell("생성된 항목이 없습니다.", false)}</w:tr>`;

    const documentXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:pPr><w:spacing w:before="0" w:after="100"/></w:pPr>
      ${makeRuns(docTitle, { bold: true, color: "1E3A5F", sz: 32 })}
    </w:p>
    <w:p>
      <w:pPr><w:spacing w:before="0" w:after="200"/></w:pPr>
      ${makeRuns(`생성 시각: ${createdAt}   |   총 항목 수: ${rows.length}건   |   문서 버전: v2.0`, { color: "525866", sz: 19 })}
    </w:p>
    <w:tbl>
      <w:tblPr>
        <w:tblW w:w="5000" w:type="pct"/>
        <w:tblBorders>
          <w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
          <w:left w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
          <w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
          <w:right w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>
          <w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>
          <w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>
        </w:tblBorders>
      </w:tblPr>
      ${headerRowXml}
      ${bodyRowsXml}
    </w:tbl>
    <w:sectPr>
      <w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>
      <w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" w:header="450" w:footer="450" w:gutter="0"/>
    </w:sectPr>
  </w:body>
</w:document>`;

    const contentTypesXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>`;

    const rootRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>`;

    const docRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>`;

    try {
      const zip = new window.JSZip();
      zip.file("[Content_Types].xml", contentTypesXml);
      zip.file("_rels/.rels", rootRelsXml);
      zip.file("word/_rels/document.xml.rels", docRelsXml);
      zip.file("word/document.xml", documentXml);
      const blob = await zip.generateAsync({
        type: "blob",
        mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      });
      downloadBlob(blob, `${safeEcu}_${meta.code}_v2.0.docx`);
      showToast(`${meta.code} Word(.docx) 파일(${rows.length}건)을 다운로드했습니다.`, "success");
    } catch (err) {
      showToast(`${meta.code} Word 생성 중 오류: ${err.message || err}`, "error");
    }
  }

  const DOC_COLUMNS = {
    rtm: [
      { key: "crs_id", label: "CRS ID", editable: false },
      { key: "domain", label: "영역", editable: false },
      { key: "title_ko", label: "요구사항 제목", editable: true },
      { key: "syrs_id", label: "SyRS", editable: false },
      { key: "srs_id", label: "SRS", editable: false },
      { key: "syrts_id", label: "SyRTS", editable: false },
      { key: "srts_ids", label: "SRTS", editable: false },
      { key: "asil", label: "ASIL", editable: true },
      { key: "review_status", label: "검토 상태", editable: true },
    ],
    syrs: [
      { key: "req_id", label: "SyRS ID", editable: false },
      { key: "parent_crs_id", label: "상위 CRS", editable: false },
      { key: "title", label: "제목", editable: true },
      { key: "description", label: "시스템 요구사항 본문", editable: true },
      { key: "asil", label: "ASIL", editable: true },
      { key: "review_status", label: "검토 상태", editable: true },
    ],
    srs: [
      { key: "req_id", label: "SRS ID", editable: false },
      { key: "parent_syrs_id", label: "상위 SyRS", editable: false },
      { key: "title", label: "제목", editable: true },
      { key: "description", label: "SW 요구사항 본문", editable: true },
      { key: "verification", label: "검증 방법", editable: true },
      { key: "review_status", label: "검토 상태", editable: true },
    ],
    syrts: [
      { key: "test_id", label: "SyRTS ID", editable: false },
      { key: "target_req_id", label: "대상 SyRS", editable: false },
      { key: "title", label: "시험 항목", editable: true },
      { key: "input_condition", label: "입력 조건", editable: true },
      { key: "expected_result", label: "기대 결과", editable: true },
      { key: "review_status", label: "검토 상태", editable: true },
    ],
    srts: [
      { key: "test_id", label: "SRTS ID", editable: false },
      { key: "target_req_id", label: "대상 SRS", editable: false },
      { key: "title", label: "SW 시험 항목", editable: true },
      { key: "input_condition", label: "입력 조건", editable: true },
      { key: "expected_result", label: "기대 결과", editable: true },
      { key: "review_status", label: "검토 상태", editable: true },
    ],
  };

  function renderScreenSpecs() {
    const resC = state.activeData?.res_c || {};
    const targetIds = getSampleCrsIds(state.sampleGroup);
    const targetSet = new Set(targetIds);
    const diffStats = computeHumanEditDiff(targetIds);

    const cols = DOC_COLUMNS[state.specDocTab] || DOC_COLUMNS.rtm;
    const allRows = resC[state.specDocTab] || [];
    const origRows = state.baseResC?.[state.specDocTab] || [];
    const q = state.specQuery.trim().toLowerCase();

    const filteredRows = allRows
      .map((r, idx) => ({ row: r, orig: origRows[idx] || {}, idx }))
      .filter(({ row }) => {
        const cid = state.specDocTab === "rtm" ? row.crs_id : row.parent_crs_id;
        if (state.sampleGroup !== "ALL" && !targetSet.has(cid)) return false;
        if (state.specHoldOnly && !String(row.review_status || "").includes("보류") && !String(row.review_status || "").includes("주의")) return false;
        if (q) {
          const hay = JSON.stringify(row).toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

    const vNodeActive = { rtm: "RTM", syrs: "SyRS", srs: "SRS", syrts: "SyRTS", srts: "SRTS" }[state.specDocTab] || "RTM";
    const selectedCrsLabel = state.selectedSpecCrsId ? ` · 선택 CRS: ${state.selectedSpecCrsId}` : "";

    const stickyReviewBarHtml = state.timer.running
      ? `
        <div class="review-sticky-bar" role="status" aria-live="polite">
          <div class="review-sticky-left">
            <span class="review-sticky-dot ${state.timer.paused ? "paused" : ""}" aria-hidden="true"></span>
            <strong>${state.timer.paused ? "검수 일시정지됨" : "검수 진행 중"}</strong>
            <span class="review-sticky-sep">|</span>
            <span id="sticky-timer-clock" class="review-sticky-clock">${formatSec(state.timer.elapsedSec)}</span>
            <span class="review-sticky-sep">|</span>
            <span>검수 대상 <strong>${diffStats.reviewed_crs_count}건</strong></span>
            <span class="review-sticky-sep">|</span>
            <span>수정 <strong>${diffStats.edited_cells}셀</strong></span>
          </div>
          <div class="review-sticky-actions">
            <button id="btn-sticky-pause" class="btn btn-sm" type="button">${state.timer.paused ? "재개" : "일시정지"}</button>
            <button id="btn-sticky-save" class="btn btn-primary btn-sm" type="button">검수 완료</button>
          </div>
        </div>`
      : "";

    return `
      ${stickyReviewBarHtml}

      <div class="page-header">
        <div>
          <h1 class="page-title">사양서 · 추적표 (V-Model 4종 + RTM)</h1>
          <p class="page-desc">셀을 직접 클릭해 인라인 편집할 수 있으며, 수정 내용은 검수 타이머의 편집률과 Excel 내보내기에 즉시 반영됩니다.</p>
        </div>
        <div class="spec-export-bar">
          <div class="view-switch" role="tablist" aria-label="사양서 보기 모드">
            <button class="view-switch-btn ${state.specsViewMode === "table" ? "active" : ""}" data-sview="table" type="button" role="tab">표 보기</button>
            <button class="view-switch-btn ${state.specsViewMode === "flow" ? "active" : ""}" data-sview="flow" type="button" role="tab">추적 관계 보기</button>
          </div>
          <button id="btn-export-xlsx" class="btn btn-primary btn-sm" type="button">통합 RTM (.xlsx)</button>
          <div class="spec-docx-group" aria-label="4종 사양서 Word 개별 다운로드">
            <button class="btn btn-sm" data-export-docx="syrs" type="button">SyRS (.docx)</button>
            <button class="btn btn-sm" data-export-docx="srs" type="button">SRS (.docx)</button>
            <button class="btn btn-sm" data-export-docx="syrts" type="button">SyRTS (.docx)</button>
            <button class="btn btn-sm" data-export-docx="srts" type="button">SRTS (.docx)</button>
          </div>
          <button id="btn-export-json" class="btn btn-sm" type="button">JSON</button>
        </div>
      </div>

      <!-- Collapsible Interactive V-Model Trace View -->
      <details class="accordion" style="margin-bottom:16px;">
        <summary>인터랙티브 V-모델 추적 뷰 열기 (현재 활성 계층: ${escapeHtml(vNodeActive)}${escapeHtml(selectedCrsLabel)})</summary>
        <div class="accordion-body">
          ${renderLiveVModelSvg(vNodeActive)}
        </div>
      </details>

      <!-- Human Review & Edit Time Measurement Panel -->
      <section class="timer-panel">
        <div class="timer-top">
          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
            <div>
              <div style="font-size:12px;color:var(--text-secondary);font-weight:600;">사람 검수 · 수정 시간 실측</div>
              <div id="timer-clock-display" class="timer-clock">${formatSec(state.timer.elapsedSec)}</div>
            </div>
            <select id="sample-group-select" class="select" style="width:auto;min-width:260px;" aria-label="검수 표본 그룹">
              <option value="A" ${state.sampleGroup === "A" ? "selected" : ""}>표본 A · 한글 OEM 5건 (OEM-CRS-001~005)</option>
              <option value="B" ${state.sampleGroup === "B" ? "selected" : ""}>표본 B · 영문 공식 표준 5건 (AUTOSAR RS/SRS)</option>
              <option value="C" ${state.sampleGroup === "C" ? "selected" : ""}>표본 C · 영문 모순 연계·고난도 5건 (FOX/RIT)</option>
              <option value="ALL" ${state.sampleGroup === "ALL" ? "selected" : ""}>전체 (${(resC.rtm || []).length}건)</option>
            </select>
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <button id="btn-timer-start" class="btn btn-accent btn-sm" type="button" ${state.timer.running ? "disabled" : ""}>검수 시작</button>
            <button id="btn-timer-pause" class="btn btn-sm" type="button" ${!state.timer.running ? "disabled" : ""}>${state.timer.paused ? "재개" : "일시정지"}</button>
            <button id="btn-timer-cancel" class="btn btn-ghost btn-sm" type="button" ${!state.timer.running ? "disabled" : ""}>취소</button>
            <button id="btn-timer-save" class="btn btn-primary btn-sm" type="button">검수 완료 · 실측 저장</button>
            <button id="btn-download-logs" class="btn btn-sm" type="button" title="실측 로그 JSON 백업">로그 JSON</button>
          </div>
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:10px;font-size:12.5px;color:var(--text-secondary);">
          <span>대상 범위: <strong>${diffStats.reviewed_crs_count}건</strong> (${diffStats.total_rows}행)</span>
          <span>수정된 셀: <strong>${diffStats.edited_cells} / ${diffStats.total_cells}</strong> (${diffStats.cell_edit_rate_pct}%)</span>
          <span>문자 편집률: <strong>${diffStats.char_edit_rate_pct}%</strong></span>
        </div>

        <div class="dod-grid">
          ${Object.keys(state.dod)
            .map(
              (k) => `<label class="check-pill"><input type="checkbox" data-dod="${escapeHtml(k)}" ${state.dod[k] ? "checked" : ""} /><span>DoD: ${escapeHtml(k)}</span></label>`
            )
            .join("")}
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px;">
          ${["문구 다듬기", "수치/조건 보정", "시험 기준 보완", "보류 상태 확정"]
            .map(
              (t) => `<label class="check-pill"><input type="checkbox" data-etype="${escapeHtml(t)}" ${state.editTypes.has(t) ? "checked" : ""} /><span>${escapeHtml(t)}</span></label>`
            )
            .join("")}
          <input id="review-memo-input" class="input" style="flex:1;min-width:180px;" type="text" value="${escapeHtml(state.reviewMemo)}" placeholder="검수 메모 (선택)" />
        </div>

        ${
          diffStats.changes.length
            ? `
          <details class="accordion" style="margin-top:10px;">
            <summary>수정 전후 비교 (${diffStats.changes.length}건 변경됨)</summary>
            <div class="accordion-body">
              <div class="table-wrap" style="max-height:160px;overflow-y:auto;">
                <table class="data-table">
                  <thead><tr><th>문서</th><th>행 ID</th><th>필드</th><th>수정 전</th><th>수정 후</th></tr></thead>
                  <tbody>
                    ${diffStats.changes
                      .slice(0, 40)
                      .map(
                        (ch) => `<tr><td class="mono">${escapeHtml(ch.table)}</td><td class="mono">${escapeHtml(ch.row_id)}</td><td>${escapeHtml(ch.field)}</td><td class="diff-del">${escapeHtml(ch.before)}</td><td class="diff-add">${escapeHtml(ch.after)}</td></tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
          </details>`
            : ""
        }
      </section>

      <!-- Document Tabs + Search / Hold Filter -->
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
        <div class="pill-bar">
          ${[
            ["rtm", `RTM (${(resC.rtm || []).length})`],
            ["syrs", `SyRS (${(resC.syrs || []).length})`],
            ["srs", `SRS (${(resC.srs || []).length})`],
            ["syrts", `SyRTS (${(resC.syrts || []).length})`],
            ["srts", `SRTS (${(resC.srts || []).length})`],
          ]
            .map(
              ([k, lbl]) => `<button class="filter-pill ${state.specDocTab === k ? "active" : ""}" data-sdoc="${k}" type="button">${lbl}</button>`
            )
            .join("")}
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <label class="check-pill">
            <input id="spec-hold-only" type="checkbox" ${state.specHoldOnly ? "checked" : ""} />
            <span>보류·주의만 보기</span>
          </label>
          <input id="spec-search" class="input" style="width:220px;" type="search" value="${escapeHtml(state.specQuery)}" placeholder="표 내 검색 (/)" />
        </div>
      </div>

      ${
        state.specsViewMode === "flow"
          ? `<div id="specs-flow-mount" class="viz-mount-frame"></div>`
          : `
      <!-- Inline Editable Data Table -->
      <div class="table-wrap" style="max-height:520px;overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr>${cols.map((c) => `<th>${escapeHtml(c.label)}</th>`).join("")}</tr>
          </thead>
          <tbody>
            ${filteredRows
              .map(({ row, orig, idx }) => {
                const cid = state.specDocTab === "rtm" ? row.crs_id : row.parent_crs_id;
                let rowHasEdit = false;
                const cells = cols
                  .map((col) => {
                    const rawVal = Array.isArray(row[col.key]) ? row[col.key].join(", ") : String(row[col.key] ?? "");
                    const origVal = Array.isArray(orig[col.key]) ? orig[col.key].join(", ") : String(orig[col.key] ?? "");
                    const edited = rawVal.trim() !== origVal.trim();
                    if (edited) rowHasEdit = true;
                    if (col.key === "review_status") {
                      const opts = REVIEW_STATUS_OPTIONS.includes(rawVal)
                        ? REVIEW_STATUS_OPTIONS
                        : rawVal
                        ? [rawVal, ...REVIEW_STATUS_OPTIONS]
                        : REVIEW_STATUS_OPTIONS;
                      const tone = getReviewStatusTone(rawVal);
                      return `<td class="status-cell ${edited ? "edited cell-edited" : ""}">
                        <select class="status-select tone-${tone}" data-ridx="${idx}" data-field="review_status" aria-label="검토 상태 선택">
                          ${opts.map((opt) => `<option value="${escapeHtml(opt)}" ${opt === rawVal ? "selected" : ""}>${escapeHtml(opt)}</option>`).join("")}
                        </select>
                      </td>`;
                    }
                    if (col.editable) {
                      return `<td class="editable-cell ${edited ? "edited cell-edited" : ""}" contenteditable="true" data-ridx="${idx}" data-field="${col.key}">${escapeHtml(rawVal)}</td>`;
                    }
                    return `<td class="mono" style="white-space:nowrap;">${escapeHtml(rawVal)}</td>`;
                  })
                  .join("");
                const isSelected = Boolean(cid && cid === state.selectedSpecCrsId);
                return `<tr class="${rowHasEdit ? "row-edited" : ""} ${isSelected ? "row-selected" : ""}" data-spec-crs="${escapeHtml(cid || "")}">${cells}</tr>`;
              })
              .join("") || `<tr><td colspan="${cols.length}" style="text-align:center;color:var(--text-muted);padding:20px;">표시할 항목이 없습니다.</td></tr>`}
          </tbody>
        </table>
      </div>`
      }
    `;
  }

  function bindScreenSpecs() {
    document.querySelectorAll("[data-sview]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.specsViewMode = btn.dataset.sview;
        renderActiveView();
      });
    });
    document.getElementById("btn-sticky-pause")?.addEventListener("click", togglePauseTimer);
    document.getElementById("btn-sticky-save")?.addEventListener("click", saveHumanReviewLog);

    document.getElementById("btn-export-xlsx")?.addEventListener("click", exportIntegratedExcel);
    document.querySelectorAll("[data-export-docx]").forEach((btn) => {
      btn.addEventListener("click", () => exportSpecDocx(btn.dataset.exportDocx));
    });
    document.getElementById("btn-export-json")?.addEventListener("click", () => {
      downloadBlob(JSON.stringify(state.activeData, null, 2), "VSPEC_Result.json", "application/json;charset=utf-8");
      showToast("현재 분석 결과 JSON을 다운로드했습니다.", "success");
    });
    document.getElementById("btn-download-logs")?.addEventListener("click", () => {
      downloadBlob(JSON.stringify(state.humanLogs, null, 2), "human_review_log.json", "application/json;charset=utf-8");
      showToast("사람 검수 실측 로그 JSON을 다운로드했습니다.", "success");
    });

    document.getElementById("sample-group-select")?.addEventListener("change", (e) => {
      state.sampleGroup = e.target.value;
      renderActiveView();
    });
    document.getElementById("btn-timer-start")?.addEventListener("click", startTimer);
    document.getElementById("btn-timer-pause")?.addEventListener("click", togglePauseTimer);
    document.getElementById("btn-timer-cancel")?.addEventListener("click", () => stopTimer(false));
    document.getElementById("btn-timer-save")?.addEventListener("click", saveHumanReviewLog);

    document.querySelectorAll("[data-dod]").forEach((cb) => {
      cb.addEventListener("change", () => {
        state.dod[cb.dataset.dod] = cb.checked;
      });
    });
    document.querySelectorAll("[data-etype]").forEach((cb) => {
      cb.addEventListener("change", () => {
        if (cb.checked) state.editTypes.add(cb.dataset.etype);
        else state.editTypes.delete(cb.dataset.etype);
      });
    });
    document.getElementById("review-memo-input")?.addEventListener("input", (e) => {
      state.reviewMemo = e.target.value;
    });

    document.querySelectorAll("[data-sdoc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.specDocTab = btn.dataset.sdoc;
        renderActiveView();
      });
    });
    document.getElementById("spec-hold-only")?.addEventListener("change", (e) => {
      state.specHoldOnly = e.target.checked;
      renderActiveView();
    });
    document.getElementById("spec-search")?.addEventListener("input", (e) => {
      state.specQuery = e.target.value;
      renderActiveView();
      const el = document.getElementById("spec-search");
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });

    if (state.specsViewMode === "flow") {
      const mountEl = document.getElementById("specs-flow-mount");
      if (mountEl) {
        if (typeof window.VSPEC_RTM_FLOW?.mount === "function") {
          const targetCrsIds = getSampleCrsIds(state.sampleGroup);
          const diffStats = computeHumanEditDiff(targetCrsIds);
          const editedCrsIds = Array.from(new Set(diffStats.changes.map((ch) => ch.crs_id).filter(Boolean)));
          window.VSPEC_RTM_FLOW.mount(mountEl, state.activeData, {
            targetCrsIds,
            selectedCrsId: state.selectedSpecCrsId,
            editedCrsIds,
            searchQuery: state.specQuery,
            flaggedOnly: state.specHoldOnly,
            onSelectCrs: (crsId) => {
              state.selectedSpecCrsId = crsId;
            },
            onJumpSpecTab: (docTab, crsId) => {
              if (docTab) state.specDocTab = docTab;
              if (crsId) state.selectedSpecCrsId = crsId;
              state.specsViewMode = "table";
              renderActiveView();
            },
          });
        } else {
          mountEl.innerHTML = `
            <div class="viz-fallback">
              <strong>RTM 추적 관계 흐름 모듈(rtm_flow.js)을 준비 중입니다</strong>
              <p style="margin:0;font-size:13.5px;">표 보기에서 모든 사양서 인라인 편집과 검수 타이머를 바로 사용하실 수 있습니다.</p>
            </div>`;
        }
      }
    } else {
      // Row selection synced with 추적 관계 보기 & V-Model trace view
      document.querySelectorAll("tr[data-spec-crs]").forEach((tr) => {
        tr.addEventListener("click", (e) => {
          if (e.target?.isContentEditable) return;
          const cid = tr.dataset.specCrs;
          if (cid && cid !== state.selectedSpecCrsId) {
            state.selectedSpecCrsId = cid;
            document.querySelectorAll("tr[data-spec-crs]").forEach((r) => r.classList.toggle("row-selected", r.dataset.specCrs === cid));
          }
        });
      });

      // Inline review_status dropdown change
      document.querySelectorAll(".status-select").forEach((sel) => {
        sel.addEventListener("click", (e) => e.stopPropagation());
        sel.addEventListener("change", () => {
          const ridx = Number(sel.dataset.ridx);
          const field = sel.dataset.field;
          const rows = state.activeData?.res_c?.[state.specDocTab];
          if (rows && rows[ridx]) {
            rows[ridx][field] = sel.value;
            renderActiveView();
          }
        });
      });

      // Inline cell editing (auto-clears .cell-edited when reverted to original value)
      document.querySelectorAll(".editable-cell").forEach((cell) => {
        cell.addEventListener("blur", () => {
          const ridx = Number(cell.dataset.ridx);
          const field = cell.dataset.field;
          const val = cell.textContent.trim();
          const rows = state.activeData?.res_c?.[state.specDocTab];
          if (rows && rows[ridx]) {
            rows[ridx][field] = val;
            renderActiveView();
          }
        });
      });
    }

    wireVModelSvgNodes();
  }

  // ------------------------------------------------------------------------
  // 9. Screen 5: 성능 검증 · 시간 분석 (Pure Interactive SVG Charts + Honest Footnotes)
  // ------------------------------------------------------------------------
  function svgLineChartBmsTuning() {
    const pts = [
      { label: "1차 기본", val: 38.5 },
      { label: "2차 청킹", val: 53.9 },
      { label: "3차 한영RAG", val: 61.5 },
      { label: "4차 프롬프트", val: 76.9 },
      { label: "5차 최종", val: 100.0 },
    ];
    const W = 460, H = 200, padL = 42, padR = 20, padT = 18, padB = 34;
    const xStep = (W - padL - padR) / (pts.length - 1);
    const yMap = (v) => padT + ((100 - v) / 100) * (H - padT - padB);
    const coords = pts.map((p, i) => ({ x: padL + i * xStep, y: yMap(p.val), ...p }));
    const poly = coords.map((c) => `${c.x},${c.y}`).join(" ");
    const targetY = yMap(85);

    return `
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">
        ${[0, 25, 50, 75, 100]
          .map(
            (v) => `<line x1="${padL}" y1="${yMap(v)}" x2="${W - padR}" y2="${yMap(v)}" stroke="var(--border-subtle)" stroke-width="1" />
                    <text x="${padL - 8}" y="${yMap(v) + 4}" text-anchor="end" fill="var(--text-muted)" font-size="10" font-family="JetBrains Mono">${v}%</text>`
          )
          .join("")}
        <line x1="${padL}" y1="${targetY}" x2="${W - padR}" y2="${targetY}" stroke="#D97706" stroke-width="1.3" stroke-dasharray="4 4" />
        <text x="${W - padR}" y="${targetY - 5}" text-anchor="end" fill="#D97706" font-size="10" font-weight="600">목표 85%</text>
        <polyline points="${poly}" fill="none" stroke="#0055FF" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
        ${coords
          .map(
            (c) => `
          <circle cx="${c.x}" cy="${c.y}" r="5" fill="var(--bg-surface)" stroke="#0055FF" stroke-width="2.4" class="svg-tip-target" data-tip="${escapeHtml(c.label)}: 재현율 ${c.val}%" />
          <text x="${c.x}" y="${c.y - 9}" text-anchor="middle" fill="var(--text-primary)" font-size="10.5" font-weight="700" font-family="JetBrains Mono">${c.val}%</text>
          <text x="${c.x}" y="${H - 10}" text-anchor="middle" fill="var(--text-secondary)" font-size="10.5">${escapeHtml(c.label)}</text>`
          )
          .join("")}
      </svg>`;
  }

  function svgBarBeforeAfter() {
    const W = 460, H = 200, padL = 44, padR = 24, padT = 22, padB = 34;
    const yMap = (v) => padT + ((100 - v) / 100) * (H - padT - padB);
    const bars = [
      { label: "Before (개선 전)", val: 16.67, color: "#64748B", note: "1/6 검출 (단순 임베딩)" },
      { label: "After (교차검색 적용)", val: 100.0, color: "#0055FF", note: "6/6 검출 (FPR 0.0%)" },
    ];
    return `
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">
        ${[0, 25, 50, 75, 100]
          .map(
            (v) => `<line x1="${padL}" y1="${yMap(v)}" x2="${W - padR}" y2="${yMap(v)}" stroke="var(--border-subtle)" stroke-width="1" />
                    <text x="${padL - 8}" y="${yMap(v) + 4}" text-anchor="end" fill="var(--text-muted)" font-size="10" font-family="JetBrains Mono">${v}%</text>`
          )
          .join("")}
        ${bars
          .map((b, i) => {
            const x = padL + 55 + i * 175;
            const y = yMap(b.val);
            const h = yMap(0) - y;
            return `
              <rect x="${x}" y="${y}" width="88" height="${h}" rx="6" fill="${b.color}" class="svg-tip-target" data-tip="${escapeHtml(b.label)}: ${b.val}% (${escapeHtml(b.note)})" />
              <text x="${x + 44}" y="${y - 7}" text-anchor="middle" fill="var(--text-primary)" font-size="12" font-weight="700" font-family="JetBrains Mono">${b.val}%</text>
              <text x="${x + 44}" y="${H - 10}" text-anchor="middle" fill="var(--text-secondary)" font-size="11">${escapeHtml(b.label)}</text>`;
          })
          .join("")}
      </svg>`;
  }

  function svgGrouped3Domains() {
    const W = 460, H = 200, padL = 42, padR = 18, padT = 24, padB = 34;
    const yMap = (v) => padT + ((100 - v) / 100) * (H - padT - padB);
    const groups = [
      { name: "EV BMS (355)", vals: [100.0, 98.88, 100.0] },
      { name: "EV OBC (29)", vals: [100.0, 100.0, 100.0] },
      { name: "AUTOSAR (326)", vals: [100.0, 99.37, 100.0] },
    ];
    const colors = ["#0055FF", "#3285FF", "#059669"];
    const names = ["모순 재현율", "변경분 정확도", "추적성 커버리지"];

    return `
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">
        ${[0, 50, 100]
          .map(
            (v) => `<line x1="${padL}" y1="${yMap(v)}" x2="${W - padR}" y2="${yMap(v)}" stroke="var(--border-subtle)" stroke-width="1" />
                    <text x="${padL - 8}" y="${yMap(v) + 4}" text-anchor="end" fill="var(--text-muted)" font-size="10" font-family="JetBrains Mono">${v}%</text>`
          )
          .join("")}
        ${groups
          .map((g, gi) => {
            const gx = padL + 24 + gi * 136;
            const rects = g.vals
              .map((v, vi) => {
                const bx = gx + vi * 30;
                const y = yMap(v);
                return `<rect x="${bx}" y="${y}" width="24" height="${yMap(0) - y}" rx="4" fill="${colors[vi]}" class="svg-tip-target" data-tip="${escapeHtml(g.name)} · ${names[vi]}: ${v}%" />`;
              })
              .join("");
            return `${rects}<text x="${gx + 42}" y="${H - 10}" text-anchor="middle" fill="var(--text-secondary)" font-size="10.5">${escapeHtml(g.name)}</text>`;
          })
          .join("")}
        <g transform="translate(${padL}, 10)">
          ${names
            .map(
              (nm, i) => `<rect x="${i * 124}" y="-6" width="9" height="9" rx="2" fill="${colors[i]}" />
                          <text x="${i * 124 + 13}" y="2" fill="var(--text-secondary)" font-size="10">${nm}</text>`
            )
            .join("")}
        </g>
      </svg>`;
  }

  function svgTimeStacked(latestLog) {
    const manualLow = latestLog?.time?.manual_low_min || 100;
    const manualHigh = latestLog?.time?.manual_high_min || 200;
    const aiSec = latestLog?.time?.ai_gen_sec || 8.2;
    const humanSec = latestLog?.time?.human_review_edit_sec || 281.8;
    const aiMin = aiSec / 60;
    const humanMin = humanSec / 60;
    const totalAiHuman = aiMin + humanMin;
    const maxVal = Math.max(manualHigh, totalAiHuman, 10);

    const W = 460, H = 204, padL = 122, padR = 36;
    const wMap = (v) => Math.max(5, (v / maxVal) * (W - padL - padR));
    const humanFormatted = formatSec(humanSec);

    return `
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}">
        <!-- Legend -->
        <g transform="translate(${padL}, 12)">
          <rect x="0" y="-7" width="10" height="10" rx="2" fill="#0055FF" />
          <text x="14" y="2" fill="var(--text-secondary)" font-size="10.5">AI 처리(추정 ${aiSec.toFixed(1)}초)</text>
          <rect x="140" y="-7" width="10" height="10" rx="2" fill="#059669" />
          <text x="154" y="2" fill="var(--text-secondary)" font-size="10.5">사람 검수(실측 ${escapeHtml(humanFormatted)})</text>
        </g>

        <text x="${padL - 10}" y="58" text-anchor="end" fill="var(--text-secondary)" font-size="11">기존 수작업 (하한)</text>
        <rect x="${padL}" y="42" width="${wMap(manualLow)}" height="24" rx="5" fill="#CBD5E1" class="svg-tip-target" data-tip="기존 수작업 문헌 가정 하한(20분/건): ${manualLow}분" />
        <text x="${padL + wMap(manualLow) + 6}" y="58" fill="var(--text-primary)" font-size="11" font-family="JetBrains Mono">${manualLow}분</text>

        <text x="${padL - 10}" y="108" text-anchor="end" fill="var(--text-secondary)" font-size="11">기존 수작업 (상한)</text>
        <rect x="${padL}" y="92" width="${wMap(manualHigh)}" height="24" rx="5" fill="#64748B" class="svg-tip-target" data-tip="기존 수작업 문헌 가정 상한(40분/건): ${manualHigh}분" />
        <text x="${padL + wMap(manualHigh) + 6}" y="108" fill="var(--text-primary)" font-size="11" font-family="JetBrains Mono">${manualHigh}분</text>

        <text x="${padL - 10}" y="158" text-anchor="end" fill="var(--text-primary)" font-weight="700" font-size="11">V-SPEC (AI+사람)</text>
        <rect x="${padL}" y="142" width="${wMap(aiMin)}" height="24" rx="3" fill="#0055FF" class="svg-tip-target" data-tip="AI 초안 처리(추정): ${aiSec.toFixed(1)}초" />
        <rect x="${padL + wMap(aiMin)}" y="142" width="${wMap(humanMin)}" height="24" rx="4" fill="#059669" class="svg-tip-target" data-tip="사람 검수·수정(실측): ${escapeHtml(humanFormatted)} (${humanMin.toFixed(1)}분)" />
        <text x="${padL + wMap(aiMin) + wMap(humanMin) + 8}" y="158" fill="var(--success)" font-weight="700" font-size="11.5" font-family="JetBrains Mono">${totalAiHuman.toFixed(1)}분</text>
        <text x="${padL}" y="190" fill="var(--text-muted)" font-size="10">*문헌 가정 100~200분(20~40분/건) 대비 · 표본 5건 파일럿 실측</text>
      </svg>`;
  }

  function renderScreenEval() {
    const m = state.bundle?.eval_metrics || {};
    const extBefore = m.external_holdout_before?.track2?.e2e || {};
    const extAfter = m.external_holdout_after?.track2?.e2e || {};
    const extDiffPct = m.external_holdout_after?.track1?.b_accuracy_pct ?? 99.37;
    const latestLog = state.humanLogs[state.humanLogs.length - 1] || null;
    const latestMin = latestLog ? (latestLog.time.ai_plus_human_sec / 60).toFixed(1) : "4.8";
    const latestLowRed = latestLog?.time?.time_reduction_low_pct ?? 95.2;
    const latestHighRed = latestLog?.time?.time_reduction_high_pct ?? 97.6;

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">성능 검증 · 시간 분석</h1>
          <p class="page-desc">3개 자동차 제어기 도메인 교차 평가와 사람 검수 포함 실측 시간을 투명하게 기록합니다.</p>
        </div>
      </div>

      <!-- 4-Tile KPI Grid -->
      <section class="kpi-grid-4">
        <div class="kpi-tile static">
          <div class="kpi-label"><span>외부 AUTOSAR Diff 정확도</span><span class="badge ok">314건</span></div>
          <div class="kpi-value">${extDiffPct}%</div>
          <div class="kpi-sub">개발 미사용 공식 표준 기준</div>
        </div>
        <div class="kpi-tile static">
          <div class="kpi-label"><span>외부 E2E 모순 재현율</span><span class="badge info">+83.3%p</span></div>
          <div class="kpi-value">${extAfter.recall_pct ?? 100.0}%</div>
          <div class="kpi-sub">Before ${extBefore.recall_pct ?? 16.67}% → After ${extAfter.recall_pct ?? 100.0}%</div>
        </div>
        <div class="kpi-tile static">
          <div class="kpi-label"><span>사람 검수 포함 시간 (최근)</span><span class="badge">파일럿 실측</span></div>
          <div class="kpi-value">${latestMin}분</div>
          <div class="kpi-sub">절감률 ${latestLowRed}~${latestHighRed}% (문헌 20~40분/건 가정)</div>
        </div>
        <div class="kpi-tile static">
          <div class="kpi-label"><span>누적 평가 API 비용</span><span class="badge warn">추정치 포함</span></div>
          <div class="kpi-value">약 ₩314*</div>
          <div class="kpi-sub">*Before 임베딩 추정치 포함 누적</div>
        </div>
      </section>

      <!-- Scroll-Animated Comparison Cards -->
      <div class="charts-grid reveal" style="margin-top:20px;">
        <div class="card">
          <div class="card-body">
            <div class="kpi-label"><strong>외부 AUTOSAR 326건 E2E 모순 검출 개선</strong><span class="mono">Before 16.67% → After 100.0%</span></div>
            <div style="margin-top:12px;font-size:13.5px;color:var(--text-secondary);">Before (단순 임베딩 검색 · 1/6)</div>
            <div class="anim-bar-track"><div class="anim-bar-fill" data-target-w="16.67%" style="background:#64748B;"></div></div>
            <div style="margin-top:10px;font-size:13.5px;color:var(--text-secondary);">After (교차 계층 검색 보강 · 6/6 · FPR 0%)</div>
            <div class="anim-bar-track"><div class="anim-bar-fill" data-target-w="100%" style="background:#0055FF;"></div></div>
          </div>
        </div>
        <div class="card">
          <div class="card-body">
            <div class="kpi-label"><strong>투입 시간 비교 (5건 표본 기준)</strong><span class="mono">${latestMin}분 vs 100~200분</span></div>
            <div style="margin-top:12px;font-size:13.5px;color:var(--text-secondary);">수작업 기준 범위 (문헌 기준 20~40분/건 가정 · 대조군 부재)</div>
            <div class="anim-bar-track"><div class="anim-bar-fill" data-target-w="100%" style="background:#64748B;"></div></div>
            <div style="margin-top:10px;font-size:13.5px;color:var(--text-secondary);">AI 초안 + 사람 검수 실측 (파일럿 실측)</div>
            <div class="anim-bar-track"><div class="anim-bar-fill" data-target-w="${Math.max(4, Math.min(100, (Number(latestMin) / 200) * 100)).toFixed(1)}%" style="background:#059669;"></div></div>
          </div>
        </div>
      </div>

      <!-- 4 High-Res Interactive SVG Charts -->
      <div class="charts-grid reveal" style="margin-top:16px;">
        <div class="card chart-box">
          <h3 class="card-title" style="margin-bottom:8px;">1. EV BMS 5단계 튜닝 재현율 곡선</h3>
          ${svgLineChartBmsTuning()}
        </div>
        <div class="card chart-box">
          <h3 class="card-title" style="margin-bottom:8px;">2. 외부 AUTOSAR 326건 Before vs After</h3>
          ${svgBarBeforeAfter()}
        </div>
        <div class="card chart-box">
          <h3 class="card-title" style="margin-bottom:8px;">3. 3개 도메인 교차 검증 비교</h3>
          ${svgGrouped3Domains()}
        </div>
        <div class="card chart-box">
          <h3 class="card-title" style="margin-bottom:8px;">4. 투입 시간 구성 비교 (수작업 vs AI+사람)</h3>
          ${svgTimeStacked(latestLog)}
        </div>
      </div>

      <!-- Transparent Dataset Nature & Evaluation Scope Classification -->
      <div class="section-header reveal">
        <div>
          <h3 class="section-title">평가 데이터 성격 분류 및 해석 유의사항</h3>
          <p class="section-desc">개발용 조정 데이터, 외부 1차 블라인드, 일반화 재측정, 파일럿 실측을 명확히 구분해 표기합니다.</p>
        </div>
      </div>
      <div class="table-wrap reveal">
        <table class="data-table eval-dataset-table">
          <thead>
            <tr>
              <th>평가 데이터셋</th>
              <th>데이터 성격 분류</th>
              <th>주요 지표</th>
              <th>해석 시 유의사항 (한계 명시)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>EV BMS (355건)</strong></td>
              <td><span class="dataset-tag dev">개발 · 조정 데이터</span></td>
              <td class="mono">모순 재현율 100.0% · Diff 98.88%</td>
              <td>5단계 프롬프트·검색 튜닝에 직접 사용된 개발 기준 데이터셋</td>
            </tr>
            <tr>
              <td><strong>EV OBC (29건)</strong></td>
              <td><span class="dataset-tag synth">소규모 합성 평가</span></td>
              <td class="mono">모순 100.0% · Diff 100.0%</td>
              <td>직접 제작한 소규모 합성 세트로 문서 포맷 편향 한계 존재</td>
            </tr>
            <tr>
              <td><strong>외부 AUTOSAR Track 1 · Track 2 Before (314/326건)</strong></td>
              <td><span class="dataset-tag blind">외부 공식 문서 1차 블라인드</span></td>
              <td class="mono">Diff 99.37% · E2E 모순 16.67%</td>
              <td>개발 미사용 공식 표준 문서 1차 블라인드 측정(임베딩 검색 병목 확인)</td>
            </tr>
            <tr>
              <td><strong>외부 AUTOSAR Track 2 After (326건)</strong></td>
              <td><span class="dataset-tag retest">외부 병목 일반화 후 재측정</span></td>
              <td class="mono">E2E 모순 100.0% (6/6 · FPR 0%)</td>
              <td>교차 계층 검색 보강 후 동일 외부 세트 재측정 — <em>완전 미접촉 독립 평가 아님</em></td>
            </tr>
            <tr>
              <td><strong>사람 검수 기록 (${state.humanLogs.length}회)</strong></td>
              <td><span class="dataset-tag pilot">표본 5건 파일럿 실측</span></td>
              <td class="mono">${latestMin}분 (절감률 ${latestLowRed}~${latestHighRed}%)</td>
              <td>전체 88건 실측 아님 · 문헌 기준(20~40분/건) 가정 비교로 <em>수작업 대조군 부재</em></td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Cumulative Human Review Logs Table -->
      <div class="section-header reveal">
        <div>
          <h3 class="section-title">회차별 사람 검수 실측 이력 (${state.humanLogs.length}회)</h3>
          <p class="section-desc">문헌 기준 20~40분/건 가정 · 수작업 대조군 부재 · 파일럿 실측 기록 (사양서·추적표 탭에서 새 회차를 저장하면 자동 누적됩니다)</p>
        </div>
      </div>
      <div class="table-wrap reveal">
        <table class="data-table">
          <thead>
            <tr>
              <th>회차</th>
              <th>완료 시각</th>
              <th>제어기 / 범위</th>
              <th>AI 초안</th>
              <th>사람 검수</th>
              <th>합계 (건당)</th>
              <th>셀 편집률</th>
              <th>절감률 (하한~상한)</th>
            </tr>
          </thead>
          <tbody>
            ${state.humanLogs
              .map(
                (log, i) => `
              <tr>
                <td class="mono">#${i + 1}</td>
                <td class="mono" style="white-space:nowrap;">${escapeHtml((log.completed_at || "").slice(0, 16).replace("T", " "))}</td>
                <td>${escapeHtml(log.target_ecu || "-")} (${log.diff?.reviewed_crs_count || (log.target_crs_ids || []).length}건)</td>
                <td class="mono">${(log.time?.ai_gen_sec ?? 0).toFixed(1)}초</td>
                <td class="mono">${formatSec(log.time?.human_review_edit_sec ?? 0)}</td>
                <td class="mono"><strong>${((log.time?.ai_plus_human_sec ?? 0) / 60).toFixed(1)}분</strong> (${log.time?.per_crs_ai_plus_human_min ?? "-"}분/건)</td>
                <td class="mono">${log.diff?.cell_edit_rate_pct ?? 0}%</td>
                <td class="mono">${log.time?.time_reduction_low_pct ?? "-"}% ~ ${log.time?.time_reduction_high_pct ?? "-"}%</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  function bindScreenEval() {
    // Tooltip binding for SVG charts
    let tip = document.getElementById("svg-chart-tooltip");
    if (!tip) {
      tip = document.createElement("div");
      tip.id = "svg-chart-tooltip";
      tip.className = "chart-tooltip";
      document.body.appendChild(tip);
    }
    document.querySelectorAll(".svg-tip-target").forEach((el) => {
      el.addEventListener("mouseenter", (e) => {
        tip.textContent = el.dataset.tip || "";
        tip.classList.add("visible");
        tip.style.left = `${e.clientX + 12}px`;
        tip.style.top = `${e.clientY - 28}px`;
      });
      el.addEventListener("mousemove", (e) => {
        tip.style.left = `${e.clientX + 12}px`;
        tip.style.top = `${e.clientY - 28}px`;
      });
      el.addEventListener("mouseleave", () => tip.classList.remove("visible"));
    });

    // Trigger animated bar fills
    requestAnimationFrame(() => {
      document.querySelectorAll(".anim-bar-fill").forEach((bar) => {
        bar.style.width = bar.dataset.targetW || "0%";
      });
    });
  }

  // ------------------------------------------------------------------------
  // 10. Screen 6: 프로젝트 소개 (8-Step Interactive AI Demo Player)
  // ------------------------------------------------------------------------
  const DEMO_STAGES = [
    { title: "1. 원문 입고", badge: "OEM-CRS-004", body: "한글 OEM 사양서(DOCX)에서 '셀 전압 4.20V 초과 즉시 치명 결함(Fatal Error) 판정 및 고전압 컨택터 차단' 요구사항을 구조화 카드로 파싱합니다." },
    { title: "2. 조건 추출", badge: "4.20V · 즉시 차단", body: "정규식·파서가 핵심 수치(4.20V), 안전등급(ASIL-D), 동작 키워드(즉시·치명·차단)를 정밀 추출해 메타데이터로 태깅합니다." },
    { title: "3. RAG 검색", badge: "교차 계층 검색", body: "동일 제어기 내 과전압·경고·차단 관련 요구사항 후보를 임베딩 + 수치·키워드 교차 검색으로 조회합니다." },
    { title: "4. 쌍 연결", badge: "OEM-CRS-004 ↔ 011", body: "OEM-CRS-011('셀 전압 4.25V 초과 시 컨택터 차단 없는 사전 경고 및 출력 제한')을 핵심 비교 후보 쌍으로 연결합니다." },
    { title: "5. 모순 검출", badge: "Critical · 임계값 역전", body: "치명 차단 임계값(4.20V)이 사전 경고 임계값(4.25V)보다 낮아 경고가 동작하기 전에 고전압 차단이 먼저 발동하는 임계값 역전을 검출합니다." },
    { title: "6. 판단 근거", badge: "ISO 26262 안전 계층", body: "다단계 보호 계층(Warning → Derating → Fatal Shutoff) 위배 근거를 기술 문장으로 생성해 엔지니어 검증 시간을 단축합니다." },
    { title: "7. 고객 질의", badge: "OEM Q&A 초안", body: "OEM 담당자에게 경고(Warning)와 차단(Fatal Error) 임계값의 정상 계층 기준 재확인을 요청하는 질의서 초안을 자동 작성합니다." },
    { title: "8. RTM 추적", badge: "[보류 / Q&A 확인 필요]", body: "연계된 SyRS·SRS·SyRTS·SRTS·RTM 전체 행에 '[보류 / 고객 Q&A 확인 필요]' 상태를 자동 태깅해 미확정 사양의 개발 유입을 차단합니다." },
  ];

  function renderScreenAbout() {
    const st = DEMO_STAGES[state.demoStep] || DEMO_STAGES[0];
    return `
      <section class="hero-studio" style="margin-bottom:24px;">
        <div class="hero-copy">
          <span class="about-header-eyebrow">ABOUT V-SPEC · ASPICE V-MODEL AI</span>
          <h1 class="hero-title" style="font-size:clamp(32px, 3vw, 48px);">수주 사양서 검토부터<br />V-모델 추적까지</h1>
          <p class="hero-sub" style="margin-bottom:0;">V-SPEC은 자동차 전장 제어기(BMS · OBC · VCU · AUTOSAR) 개발 초기 단계의 반복적인 요구사항 대조·모순 검출·사양서 초안 작성을 AI와 엔지니어 협업으로 단축합니다.</p>
        </div>
        <div class="hero-visual-col">
          ${renderLiveVModelSvg()}
        </div>
      </section>

      <!-- 8-Step Interactive AI Demo Player -->
      <div class="card reveal">
        <div class="card-header">
          <div>
            <h2 class="card-title">8단계 AI 처리 시연 플레이어 (실제 EV BMS 사례: OEM-CRS-004)</h2>
            <p class="card-subtitle">단계를 클릭하거나 자동 재생으로 실제 모순 검출 → Q&A → RTM 보류 태깅 흐름을 확인하세요.</p>
          </div>
          <div style="display:flex;gap:6px;">
            <button id="btn-demo-play" class="btn btn-accent btn-sm" type="button">${state.demoPlaying ? "일시정지" : "자동 재생"}</button>
            <button id="btn-demo-next" class="btn btn-sm" type="button">다음 단계 →</button>
          </div>
        </div>
        <div class="card-body">
          <div class="demo-steps-bar">
            ${DEMO_STAGES.map(
              (s, i) => `<button class="demo-step-btn ${i === state.demoStep ? "active" : ""}" data-dstep="${i}" type="button">${escapeHtml(s.title)}</button>`
            ).join("")}
          </div>
          <div class="demo-stage-card">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
              <span class="badge info">STEP ${state.demoStep + 1} / 8</span>
              <span class="badge critical">${escapeHtml(st.badge)}</span>
            </div>
            <h3 style="margin:0 0 8px;font-size:16px;">${escapeHtml(st.title)}</h3>
            <p style="margin:0;font-size:14px;line-height:1.65;color:var(--text-secondary);">${escapeHtml(st.body)}</p>
          </div>
        </div>
      </div>

      <!-- 6-Stage Architecture Overview -->
      <div class="section-header reveal">
        <div>
          <h2 class="section-title">6단계 검증 파이프라인 아키텍처</h2>
          <p class="section-desc">결정론적 해시 필터와 구조화 LLM 추론을 결합해 비용과 환각을 동시에 억제합니다.</p>
        </div>
      </div>
      <div class="start-grid reveal">
        <div class="card"><div class="card-body"><span class="badge">STAGE 1-2</span><h3 style="margin:8px 0 6px;">멀티포맷 파싱 · 해시 필터</h3><p style="margin:0;font-size:13px;color:var(--text-secondary);">PDF·DOCX·RST 문서를 표준 JSON 카드로 정규화하고 SHA-256 해시로 동일 항목을 즉시 스킵합니다.</p></div></div>
        <div class="card"><div class="card-body"><span class="badge">STAGE 3-4</span><h3 style="margin:8px 0 6px;">모순 검출 · 의미 Diff</h3><p style="margin:0;font-size:13px;color:var(--text-secondary);">임계값 역전·안전 동작 충돌·단순 문구 수정을 정밀 판별하고 OEM 고객 질의서를 생성합니다.</p></div></div>
        <div class="card"><div class="card-body"><span class="badge">STAGE 5-6</span><h3 style="margin:8px 0 6px;">V-모델 생성 · 사람 검수</h3><p style="margin:0;font-size:13px;color:var(--text-secondary);">SyRS·SRS·SyRTS·SRTS·RTM 초안을 생성하고 인라인 편집·실측 타이머·Excel 내보내기를 지원합니다.</p></div></div>
      </div>
    `;
  }

  function bindScreenAbout() {
    document.querySelectorAll("[data-dstep]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.demoStep = Number(btn.dataset.dstep);
        renderActiveView();
      });
    });
    document.getElementById("btn-demo-next")?.addEventListener("click", () => {
      state.demoStep = (state.demoStep + 1) % DEMO_STAGES.length;
      renderActiveView();
    });
    document.getElementById("btn-demo-play")?.addEventListener("click", () => {
      state.demoPlaying = !state.demoPlaying;
      if (state.demoPlaying) {
        state.demoTimerId = setInterval(() => {
          if (state.activeTab !== "about") {
            clearInterval(state.demoTimerId);
            state.demoPlaying = false;
            return;
          }
          state.demoStep = (state.demoStep + 1) % DEMO_STAGES.length;
          renderActiveView();
        }, 2600);
      } else if (state.demoTimerId) {
        clearInterval(state.demoTimerId);
      }
      renderActiveView();
    });

    wireVModelSvgNodes();
  }

  // ------------------------------------------------------------------------
  // 11. View Router, Scroll Reveal, Theme & Global Shortcuts
  // ------------------------------------------------------------------------
  let revealObserver = null;
  function setupScrollReveal() {
    if (revealObserver) revealObserver.disconnect();
    const els = document.querySelectorAll(".reveal");
    if (!els.length) return;
    if (typeof IntersectionObserver === "undefined") {
      els.forEach((el) => el.classList.add("is-visible"));
      return;
    }
    const root = document.getElementById("main-viewport");
    revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          }
        });
      },
      { root, threshold: 0.06 }
    );
    els.forEach((el) => revealObserver.observe(el));
  }

  function renderActiveView(animateFade = false) {
    if (!state.activeData) return;
    unmountVisualModules();
    const root = document.getElementById("view-root");
    const isWide = state.activeTab === "conflicts" || state.activeTab === "diff" || state.activeTab === "specs";
    root.classList.toggle("wide-view", isWide);
    if (animateFade) {
      root.classList.remove("view-fade-in");
      void root.offsetWidth;
      root.classList.add("view-fade-in");
    }
    if (state.activeTab === "run") {
      root.innerHTML = renderScreenRun();
      bindScreenRun();
    } else if (state.activeTab === "conflicts") {
      root.innerHTML = renderScreenConflicts();
      bindScreenConflicts();
    } else if (state.activeTab === "diff") {
      root.innerHTML = renderScreenDiff();
      bindScreenDiff();
    } else if (state.activeTab === "specs") {
      root.innerHTML = renderScreenSpecs();
      bindScreenSpecs();
    } else if (state.activeTab === "eval") {
      root.innerHTML = renderScreenEval();
      bindScreenEval();
    } else if (state.activeTab === "about") {
      root.innerHTML = renderScreenAbout();
      bindScreenAbout();
    }
    setupScrollReveal();
  }

  function switchTab(tab) {
    if (!TAB_META[tab]) return;
    if (state.demoTimerId && tab !== "about") {
      clearInterval(state.demoTimerId);
      state.demoPlaying = false;
    }
    state.activeTab = tab;
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tab);
    });
    // Close mobile drawer if open
    document.getElementById("mobile-drawer")?.classList.remove("open");
    document.getElementById("mobile-drawer-backdrop")?.classList.remove("visible");
    document.getElementById("mobile-menu-btn")?.setAttribute("aria-expanded", "false");

    const vp = document.getElementById("main-viewport");
    if (vp) vp.scrollTop = 0;
    updateScrollProgress();
    renderActiveView(true);
  }

  function renderAll() {
    updateShellBadges();
    renderActiveView();
  }

  function applyTheme(theme) {
    state.theme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    localStorage.setItem("vspec_theme", state.theme);
    const icon = document.getElementById("theme-toggle-icon");
    const label = document.getElementById("theme-toggle-label");
    if (icon) icon.textContent = state.theme === "dark" ? "☀" : "☾";
    if (label) label.textContent = state.theme === "dark" ? "라이트" : "다크";
  }

  function updateScrollProgress() {
    const vp = document.getElementById("main-viewport");
    const bar = document.getElementById("scroll-progress-bar");
    if (!vp || !bar) return;
    const max = vp.scrollHeight - vp.clientHeight;
    const pct = max > 0 ? Math.min(100, Math.max(0, (vp.scrollTop / max) * 100)) : 0;
    bar.style.width = `${pct}%`;
  }

  function initGlobalEvents() {
    applyTheme(state.theme);

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    document.getElementById("brand-home-btn")?.addEventListener("click", () => switchTab("run"));

    const toggleMobile = (open) => {
      document.getElementById("mobile-drawer")?.classList.toggle("open", open);
      document.getElementById("mobile-drawer-backdrop")?.classList.toggle("visible", open);
      document.getElementById("mobile-menu-btn")?.setAttribute("aria-expanded", String(open));
    };
    document.getElementById("mobile-menu-btn")?.addEventListener("click", () => toggleMobile(true));
    document.getElementById("mobile-drawer-close")?.addEventListener("click", () => toggleMobile(false));
    document.getElementById("mobile-drawer-backdrop")?.addEventListener("click", () => toggleMobile(false));

    document.getElementById("theme-toggle-btn")?.addEventListener("click", () => {
      applyTheme(state.theme === "dark" ? "light" : "dark");
    });

    document.getElementById("main-viewport")?.addEventListener("scroll", updateScrollProgress, { passive: true });

    // Close hero info popover on outside click or Escape
    document.addEventListener("click", () => {
      document.getElementById("hero-info-wrap")?.classList.remove("open");
    });

    // Keyboard shortcuts: 1-6, /, J/K, Escape
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.getElementById("hero-info-wrap")?.classList.remove("open");
      }
      const tag = (e.target?.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select" || e.target?.isContentEditable) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.key >= "1" && e.key <= "6") {
        e.preventDefault();
        switchTab(TAB_ORDER[Number(e.key) - 1]);
        return;
      }
      if (e.key === "/") {
        const searchEl = document.querySelector("#view-root input[type='search']");
        if (searchEl) {
          e.preventDefault();
          searchEl.focus();
        }
        return;
      }
      if (e.key === "j" || e.key === "J" || e.key === "k" || e.key === "K") {
        const dir = e.key.toLowerCase() === "j" ? 1 : -1;
        if (state.activeTab === "conflicts") {
          const list = getFilteredConflicts();
          if (!list.length) return;
          const pos = list.findIndex((c) => c._idx === state.selectedConflictIdx);
          const next = list[(pos + dir + list.length) % list.length];
          state.selectedConflictIdx = next._idx;
          renderActiveView();
        } else if (state.activeTab === "diff") {
          const list = getFilteredDiffs();
          if (!list.length) return;
          const pos = list.findIndex((d) => d.req_id === state.selectedDiffId);
          const next = list[(pos + dir + list.length) % list.length];
          state.selectedDiffId = next.req_id;
          renderActiveView();
        }
      }
    });
  }

  // Bootstrap
  document.addEventListener("DOMContentLoaded", () => {
    initGlobalEvents();
    loadInitialData();
  });
})();
