/**
 * Vercel Serverless Function: POST /api/analyze
 * Node.js 20 ESM, zero external dependencies (uses built-in fetch & node:crypto).
 *
 * Executes:
 *  1. Module B Stage 1: Deterministic hash/text diff (v1_cards <-> v2_cards)
 *  2. Gemini Call 1: Module A (conflict detection) + Module B (semantic diff summary)
 *  3. Gemini Call 2: Module C (V-Model SyRS / SRS / SyRTS / SRTS + RTM)
 * Returns JSON with 100% identical schema to bms_snapshot.
 */

import crypto from "node:crypto";

const ALLOWED_MODELS = ["gemini-3.8-flash", "gemini-4-hydrogen"];
const MAX_V2_CARDS = 30;
const DEFAULT_MAX_ITEMS = 20;

// USD per 1M tokens (approximate conservative rates, KRW/USD = 1400)
const MODEL_PRICING_USD_PER_M = {
  "gemini-3.8-flash": { input: 0.3, output: 2.5 },
  "gemini-4-hydrogen": { input: 0.5, output: 3.0 },
};
const KRW_PER_USD = 1400;

function setCorsHeaders(res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
}

function normalizeText(text) {
  if (!text) return "";
  return String(text)
    .replace(/-\s*\n\s*/g, "")
    .replace(/[“”]/g, '"')
    .replace(/[‘’]/g, "'")
    .replace(/[•◦▪●–—▽∇∆\uf0b7\uf0a7]/g, " ")
    .replace(/(?:^|\s)[o\-*]\s+/g, " ")
    .replace(/[^\w\s.%℃°/+-가-힣]/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

function computeNormalizedHash(title, description) {
  const payload = `${normalizeText(title)}||${normalizeText(description)}`;
  return crypto.createHash("sha256").update(payload, "utf8").digest("hex").slice(0, 16);
}

function normalizeCard(raw, defaultVersion) {
  const title = String(raw?.title || raw?.req_id || "").trim();
  const description = String(raw?.description || "").trim();
  return {
    req_id: String(raw?.req_id || "").trim(),
    source_doc: String(raw?.source_doc || "uploaded_crs").trim(),
    version: String(raw?.version || defaultVersion),
    domain: String(raw?.domain || "BSW").trim(),
    section: String(raw?.section || "General").trim(),
    title,
    description,
    parameters: Array.isArray(raw?.parameters) ? raw.parameters.map(String) : [],
    asil: String(raw?.asil || "").trim(),
    parent_crs_id: String(raw?.parent_crs_id || "").trim(),
    verification: String(raw?.verification || "").trim(),
    status: String(raw?.status || "valid").trim().toLowerCase(),
    trace_refs: Array.isArray(raw?.trace_refs) ? raw.trace_refs.map(String) : [],
    normalized_hash: raw?.normalized_hash || computeNormalizedHash(title, description),
  };
}

function parseJsonWithRecovery(rawText) {
  if (!rawText || typeof rawText !== "string") {
    throw new Error("Empty response from Gemini API");
  }
  let cleaned = rawText.trim();
  const fenceMatch = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fenceMatch) {
    cleaned = fenceMatch[1].trim();
  }
  try {
    return JSON.parse(cleaned);
  } catch {
    const startObj = cleaned.indexOf("{");
    const endObj = cleaned.lastIndexOf("}");
    if (startObj !== -1 && endObj > startObj) {
      const sliced = cleaned.slice(startObj, endObj + 1);
      try {
        return JSON.parse(sliced);
      } catch {
        // Attempt trailing comma cleanup
        const repaired = sliced.replace(/,\s*([}\]])/g, "$1");
        return JSON.parse(repaired);
      }
    }
    throw new Error("Failed to parse JSON from Gemini response");
  }
}

async function callGeminiJson({ apiKey, model, systemPrompt, userPrompt }) {
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
  const body = {
    systemInstruction: {
      parts: [{ text: systemPrompt }],
    },
    contents: [
      {
        role: "user",
        parts: [{ text: userPrompt }],
      },
    ],
    generationConfig: {
      responseMimeType: "application/json",
      temperature: 0.1,
      thinkingConfig: {
        thinkingBudget: 512,
      },
    },
  };

  const resp = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey,
    },
    body: JSON.stringify(body),
  });

  if (!resp.ok) {
    const errText = await resp.text().catch(() => "");
    throw new Error(`Gemini API HTTP ${resp.status}: ${errText.slice(0, 300)}`);
  }

  const data = await resp.json();
  const parts = data?.candidates?.[0]?.content?.parts || [];
  const textPart = parts.find((p) => typeof p?.text === "string" && !p?.thought) || parts[parts.length - 1];
  const rawText = textPart?.text || "";
  const usage = data?.usageMetadata || {};

  return {
    parsed: parseJsonWithRecovery(rawText),
    usage: {
      prompt_tokens: Number(usage.promptTokenCount || 0),
      output_tokens: Number(usage.candidatesTokenCount || 0),
      thoughts_tokens: Number(usage.thoughtsTokenCount || 0),
    },
  };
}

function runDeterministicDiff(v1Cards, v2Cards) {
  const v1Map = new Map(v1Cards.map((c) => [c.req_id, c]));
  const v2Map = new Map(v2Cards.map((c) => [c.req_id, c]));

  const diffItems = [];
  const modifiedCandidates = [];
  let hashExactSkipped = 0;

  for (const [reqId, c2] of v2Map.entries()) {
    if (!v1Map.has(reqId)) {
      if (c2.status !== "obsolete") {
        diffItems.push({
          req_id: reqId,
          status: "ADDED",
          method: "deterministic_id",
          domain: c2.domain,
          source_doc: c2.source_doc,
          title: c2.title,
          v1_title: "",
          v1_desc: "",
          v2_title: c2.title,
          v2_desc: c2.description,
          change_summary: "신규 수주 CRS(v2)에서 새로 추가된 요구사항",
        });
      }
    } else {
      const c1 = v1Map.get(reqId);
      if (c1.status !== "obsolete" && c2.status === "obsolete") {
        diffItems.push({
          req_id: reqId,
          status: "DELETED",
          method: "deterministic_obsolete",
          domain: c1.domain,
          source_doc: c1.source_doc,
          title: c1.title,
          v1_title: c1.title,
          v1_desc: c1.description,
          v2_title: c2.title,
          v2_desc: c2.description,
          change_summary: "신규 CRS(v2)에서 폐기(obsolete)된 요구사항",
        });
      } else if (c1.normalized_hash === c2.normalized_hash && c1.status === c2.status) {
        hashExactSkipped += 1;
        diffItems.push({
          req_id: reqId,
          status: "UNCHANGED",
          method: "hash_exact_skip",
          domain: c2.domain,
          source_doc: c2.source_doc,
          title: c2.title,
          v1_title: c1.title,
          v1_desc: c1.description.slice(0, 320),
          v2_title: c2.title,
          v2_desc: "",
          change_summary: "기존 CRS(v1)와 동일 (1단계 해시 필터 스킵)",
        });
      } else {
        const item = {
          req_id: reqId,
          status: "MODIFIED",
          method: "llm_semantic_diff",
          domain: c2.domain,
          source_doc: c2.source_doc,
          title: c2.title,
          v1_title: c1.title,
          v1_desc: c1.description,
          v2_title: c2.title,
          v2_desc: c2.description,
          change_summary: "요구사항 내용 변경 감지",
        };
        diffItems.push(item);
        modifiedCandidates.push(item);
      }
    }
  }

  for (const [reqId, c1] of v1Map.entries()) {
    if (!v2Map.has(reqId) && c1.status !== "obsolete") {
      diffItems.push({
        req_id: reqId,
        status: "DELETED",
        method: "deterministic_removed",
        domain: c1.domain,
        source_doc: c1.source_doc,
        title: c1.title,
        v1_title: c1.title,
        v1_desc: c1.description,
        v2_title: "",
        v2_desc: "",
        change_summary: "신규 CRS(v2)에서 삭제된 요구사항",
      });
    }
  }

  return { diffItems, modifiedCandidates, hashExactSkipped };
}

function reviewStatusForCrs(crsId, criticalSet, majorSet) {
  if (criticalSet.has(crsId)) return "[보류 / 고객 Q&A 확인 필요]";
  if (majorSet.has(crsId)) return "[주의 / Q&A 검토 권장]";
  return "검토 대기";
}

function estimateCostKrw(model, promptTokens, outputTokens, thoughtsTokens) {
  const rate = MODEL_PRICING_USD_PER_M[model] || MODEL_PRICING_USD_PER_M["gemini-3.8-flash"];
  const usd =
    (promptTokens / 1_000_000) * rate.input +
    ((outputTokens + thoughtsTokens) / 1_000_000) * rate.output;
  return Math.round(usd * KRW_PER_USD * 100) / 100;
}

export default async function handler(req, res) {
  setCorsHeaders(res);

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  if (req.method !== "POST") {
    return res.status(405).json({ ok: false, error: "Method Not Allowed. Use POST." });
  }

  const startedAt = Date.now();

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : req.body || {};
    const targetEcu = String(body.target_ecu || "Automotive ECU").trim();
    const model = String(body.model || "gemini-3.8-flash").trim();
    const maxItems = Math.min(Math.max(Number(body.max_items || DEFAULT_MAX_ITEMS), 1), MAX_V2_CARDS);

    if (!ALLOWED_MODELS.includes(model)) {
      return res.status(400).json({
        ok: false,
        error: `허용되지 않은 모델입니다: ${model}. 허용 모델: ${ALLOWED_MODELS.join(", ")}`,
      });
    }

    if (!Array.isArray(body.v2_cards) || body.v2_cards.length === 0) {
      return res.status(400).json({
        ok: false,
        error: "v2_cards 배열이 비어 있거나 올바르지 않습니다.",
      });
    }

    if (body.v2_cards.length > MAX_V2_CARDS) {
      return res.status(400).json({
        ok: false,
        error: `실시간 분석은 최대 ${MAX_V2_CARDS}건까지만 지원합니다 (요청: ${body.v2_cards.length}건).`,
      });
    }

    const apiKey = (process.env.GEMINI_API_KEY || "").trim();
    if (!apiKey) {
      return res.status(503).json({
        ok: false,
        error:
          "서버에 GEMINI_API_KEY 환경변수가 설정되지 않았습니다. Vercel 환경변수 또는 로컬 .env에 키를 등록한 뒤 다시 시도해 주세요.",
      });
    }

    const v1Cards = (Array.isArray(body.v1_cards) ? body.v1_cards : [])
      .map((c) => normalizeCard(c, "v1"))
      .filter((c) => c.req_id);
    const v2Cards = body.v2_cards.map((c) => normalizeCard(c, "v2")).filter((c) => c.req_id);

    if (v2Cards.length === 0) {
      return res.status(400).json({
        ok: false,
        error: "유효한 req_id를 가진 v2_cards 항목이 없습니다.",
      });
    }

    const v2Map = new Map(v2Cards.map((c) => [c.req_id, c]));
    const v1Map = new Map(v1Cards.map((c) => [c.req_id, c]));

    // 1. Module B Stage 1: Deterministic Diff
    const { diffItems, modifiedCandidates, hashExactSkipped } = runDeterministicDiff(v1Cards, v2Cards);

    let totalPromptTokens = 0;
    let totalOutputTokens = 0;
    let totalThoughtsTokens = 0;
    let apiCalls = 0;

    // 2. Gemini Call 1: Module A (Conflict Detection) + Module B (Modified Semantic Summary)
    const call1System = [
      `당신은 자동차 전장(${targetEcu}) ASPICE/ISO 26262 요구사항 검증 수석 엔지니어입니다.`,
      "반드시 유효한 JSON 객체만 출력하세요.",
      "1) conflicts: v2 요구사항들 사이에서 수치·시간·안전동작·모드·인터페이스가 상호 배타적으로 충돌하는 실제 모순 쌍만 검출하세요. 상호 보완적이거나 계층이 다른 정상 연동은 모순이 아닙니다.",
      "2) modified_analyses: 제공된 MODIFIED 후보 각각에 대해 단순 문구/오타 수정인지(is_semantic_change: false), 기능·수치·조건의 실질적 의미 변경인지(is_semantic_change: true) 판정하고 한국어 1문장으로 change_summary를 작성하세요.",
    ].join("\n");

    const call1User = JSON.stringify(
      {
        target_ecu: targetEcu,
        v2_requirements: v2Cards.map((c) => ({
          req_id: c.req_id,
          domain: c.domain,
          source_doc: c.source_doc,
          title: c.title,
          description: c.description,
          parameters: c.parameters,
          asil: c.asil,
        })),
        modified_candidates: modifiedCandidates.map((m) => ({
          req_id: m.req_id,
          v1_title: m.v1_title,
          v1_desc: m.v1_desc,
          v2_title: m.v2_title,
          v2_desc: m.v2_desc,
        })),
        output_schema: {
          conflicts: [
            {
              id_a: "string",
              id_b: "string",
              conflict_type: "수치 모순 | 안전 동작 충돌 | 타이밍 충돌 | 조건 상충 | 인터페이스 충돌",
              severity: "Critical | Major | Minor",
              summary: "한국어 핵심 충돌 요약 (1~2문장)",
              reasoning: "구체적 기술 근거",
              customer_qa_draft: "OEM 고객사 확인 요청 Q&A 초안",
            },
          ],
          modified_analyses: [
            {
              req_id: "string",
              is_semantic_change: true,
              change_summary: "한국어 변경 요약 (1문장)",
            },
          ],
        },
      },
      null,
      2
    );

    const res1 = await callGeminiJson({
      apiKey,
      model,
      systemPrompt: call1System,
      userPrompt: call1User,
    });
    apiCalls += 1;
    totalPromptTokens += res1.usage.prompt_tokens;
    totalOutputTokens += res1.usage.output_tokens;
    totalThoughtsTokens += res1.usage.thoughts_tokens;

    const rawConflicts = Array.isArray(res1.parsed?.conflicts) ? res1.parsed.conflicts : [];
    const rawModAnalyses = Array.isArray(res1.parsed?.modified_analyses)
      ? res1.parsed.modified_analyses
      : [];

    const modAnalysisMap = new Map(rawModAnalyses.map((m) => [String(m.req_id || ""), m]));
    for (const item of diffItems) {
      if (item.status === "MODIFIED") {
        const analysis = modAnalysisMap.get(item.req_id);
        if (analysis) {
          if (analysis.is_semantic_change === false) {
            item.status = "UNCHANGED";
            item.method = "llm_semantic_skip";
            item.change_summary = analysis.change_summary || "단순 문구/포맷 변경 (실질 의미 동일)";
          } else if (analysis.change_summary) {
            item.change_summary = String(analysis.change_summary);
          }
        }
      }
    }

    const conflicts = [];
    const criticalSet = new Set();
    const majorSet = new Set();

    rawConflicts.forEach((c, idx) => {
      const idA = String(c.id_a || "").trim();
      const idB = String(c.id_b || "").trim();
      if (!idA || !idB || idA === idB) return;
      const cardA = v2Map.get(idA) || v1Map.get(idA);
      const cardB = v2Map.get(idB) || v1Map.get(idB);
      const severity = ["Critical", "Major", "Minor"].includes(c.severity) ? c.severity : "Major";
      if (severity === "Critical") {
        criticalSet.add(idA);
        criticalSet.add(idB);
      } else if (severity === "Major") {
        majorSet.add(idA);
        majorSet.add(idB);
      }
      conflicts.push({
        pair_index: idx,
        id_a: idA,
        id_b: idB,
        reasoning: String(c.reasoning || ""),
        is_conflict: true,
        conflict_type: String(c.conflict_type || "요구사항 충돌"),
        severity,
        summary: String(c.summary || ""),
        customer_qa_draft: String(c.customer_qa_draft || ""),
        doc_a: cardA?.source_doc || "",
        doc_b: cardB?.source_doc || "",
        title_a: cardA?.title || idA,
        title_b: cardB?.title || idB,
        desc_a: cardA?.description || "",
        desc_b: cardB?.description || "",
      });
    });

    const counts = { UNCHANGED: 0, MODIFIED: 0, ADDED: 0, DELETED: 0 };
    for (const d of diffItems) {
      if (counts[d.status] !== undefined) counts[d.status] += 1;
    }

    const resA = {
      candidate_pairs_checked: Math.floor((v2Cards.length * (v2Cards.length - 1)) / 2),
      conflicts_count: conflicts.length,
      conflicts,
      critical_crs_ids: Array.from(criticalSet),
      major_crs_ids: Array.from(majorSet).filter((id) => !criticalSet.has(id)),
    };

    const resB = {
      summary: {
        v1_total: v1Cards.length,
        v2_total: v2Cards.length,
        hash_exact_skipped: hashExactSkipped,
        llm_candidates_checked: modifiedCandidates.length,
        dedup_ratio_pct:
          v2Cards.length > 0 ? Math.round((counts.UNCHANGED / v2Cards.length) * 1000) / 10 : 0.0,
        counts,
      },
      diff_items: diffItems,
      srs_impacts: [],
    };

    // 3. Gemini Call 2: Module C (V-Model 4 Specs + RTM for MODIFIED/ADDED items)
    const targetIds = diffItems
      .filter((d) => d.status === "MODIFIED" || d.status === "ADDED")
      .map((d) => d.req_id)
      .slice(0, maxItems);

    const targetCards = targetIds.map((id) => v2Map.get(id)).filter(Boolean);

    let syrs = [];
    let srs = [];
    let syrts = [];
    let srts = [];
    let rtm = [];

    if (targetCards.length > 0) {
      const call2System = [
        `당신은 자동차 전장(${targetEcu}) ASPICE V-모델 사양서(SyRS, SRS, SyRTS, SRTS) 및 추적성 매트릭스(RTM) 작성 전문가입니다.`,
        "반드시 유효한 JSON 객체만 출력하세요.",
        "규칙:",
        "- 입력된 target_crs 모든 항목(100%)에 대해 각각 SyRS 1건, SRS 1건, SyRTS 1건, SRTS 2건(정상/경계·예외), RTM 1건을 생성하세요.",
        "- 원문의 수치·단위·진단코드·ASIL 등급을 누락 없이 그대로 보존하세요.",
        "- ID 규칙: SyRS-{DOMAIN}-{NNN}, SRS-{DOMAIN}-{NNN}, SyRTS-{DOMAIN}-{NNN}-01, SRTS-{DOMAIN}-{NNN}-01 / -02.",
        "- parent_crs_id와 target_req_id는 정확히 일치시켜 추적성 깨짐(0건)을 보장하세요.",
        "- review_status는 입력된 expected_review_status 값을 그대로 사용하세요.",
      ].join("\n");

      const call2User = JSON.stringify(
        {
          target_ecu: targetEcu,
          target_crs: targetCards.map((c) => ({
            req_id: c.req_id,
            domain: c.domain,
            source_doc: c.source_doc,
            title: c.title,
            description: c.description,
            parameters: c.parameters,
            asil: c.asil || "QM",
            expected_review_status: reviewStatusForCrs(c.req_id, criticalSet, majorSet),
          })),
          output_schema: {
            syrs: [
              {
                req_id: "SyRS-...",
                parent_crs_id: "string",
                domain: "string",
                title: "string",
                description: "string",
                parameters: ["string"],
                asil: "string",
                verification: "HIL | SIL | Review | Test",
                source_doc: "string",
                review_status: "string",
              },
            ],
            srs: [
              {
                req_id: "SRS-...",
                parent_syrs_id: "SyRS-...",
                parent_crs_id: "string",
                domain: "string",
                title: "string",
                description: "string",
                parameters: ["string"],
                asil: "string",
                verification: "Unit Test | SW Integration Test | SIL",
                source_doc: "string",
                review_status: "string",
              },
            ],
            syrts: [
              {
                test_id: "SyRTS-...",
                target_req_id: "SyRS-...",
                parent_crs_id: "string",
                domain: "string",
                title: "string",
                test_type: "System Test | HIL",
                precondition: "string",
                input_condition: "string",
                expected_result: "string",
                review_status: "string",
              },
            ],
            srts: [
              {
                test_id: "SRTS-...",
                target_req_id: "SRS-...",
                parent_crs_id: "string",
                domain: "string",
                title: "string",
                test_type: "SW Unit Test | Boundary Test | Fault Injection",
                precondition: "string",
                input_condition: "string",
                expected_result: "string",
                review_status: "string",
              },
            ],
            rtm: [
              {
                crs_id: "string",
                crs_source_doc: "string",
                domain: "string",
                title_ko: "string",
                syrs_id: "SyRS-...",
                srs_id: "SRS-...",
                syrts_id: "SyRTS-...",
                srts_ids: ["SRTS-...-01", "SRTS-...-02"],
                asil: "string",
                review_status: "string",
              },
            ],
          },
        },
        null,
        2
      );

      const res2 = await callGeminiJson({
        apiKey,
        model,
        systemPrompt: call2System,
        userPrompt: call2User,
      });
      apiCalls += 1;
      totalPromptTokens += res2.usage.prompt_tokens;
      totalOutputTokens += res2.usage.output_tokens;
      totalThoughtsTokens += res2.usage.thoughts_tokens;

      syrs = Array.isArray(res2.parsed?.syrs) ? res2.parsed.syrs : [];
      srs = Array.isArray(res2.parsed?.srs) ? res2.parsed.srs : [];
      syrts = Array.isArray(res2.parsed?.syrts) ? res2.parsed.syrts : [];
      srts = Array.isArray(res2.parsed?.srts) ? res2.parsed.srts : [];
      rtm = Array.isArray(res2.parsed?.rtm) ? res2.parsed.rtm : [];

      // Enforce review_status consistency
      for (const row of [...syrs, ...srs, ...syrts, ...srts]) {
        const cid = row.parent_crs_id || "";
        row.review_status = reviewStatusForCrs(cid, criticalSet, majorSet);
      }
      for (const row of rtm) {
        const cid = row.crs_id || "";
        row.review_status = reviewStatusForCrs(cid, criticalSet, majorSet);
      }
    }

    const holdQaCount = rtm.filter((r) => String(r.review_status || "").includes("보류")).length;

    const resC = {
      summary: {
        target_crs_count: targetCards.length,
        syrs_count: syrs.length,
        srs_count: srs.length,
        syrts_count: syrts.length,
        srts_count: srts.length,
        hold_qa_count: holdQaCount,
      },
      syrs,
      srs,
      syrts,
      srts,
      rtm,
    };

    const elapsedSec = Math.round(((Date.now() - startedAt) / 1000) * 10) / 10;
    const estCostKrw = estimateCostKrw(model, totalPromptTokens, totalOutputTokens, totalThoughtsTokens);

    return res.status(200).json({
      target_ecu: targetEcu,
      v1_cards: v1Cards,
      v2_cards: v2Cards,
      res_a: resA,
      res_b: resB,
      res_c: resC,
      model,
      elapsed_sec: elapsedSec,
      est_cost_krw: estCostKrw,
      api_stats: {
        api_calls: apiCalls,
        cache_hits: 0,
        prompt_tokens: totalPromptTokens,
        output_tokens: totalOutputTokens,
        thoughts_tokens: totalThoughtsTokens,
      },
      is_snapshot: false,
    });
  } catch (err) {
    return res.status(500).json({
      ok: false,
      error: `분석 처리 중 오류가 발생했습니다: ${err?.message || String(err)}`,
    });
  }
}
