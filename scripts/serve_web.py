"""
V-SPEC 로컬 웹 미리보기 & 실측 로그 저장용 Python stdlib 개발 서버.

실행 예:
  .venv\\Scripts\\python.exe scripts/serve_web.py --port 8000

지원 기능:
  - public/ 정적 파일 서빙
  - GET  /api/health      : .env 런타임 GEMINI_API_KEY 존재 여부(불리언) 반환
  - POST /api/analyze     : api/analyze.mjs와 100% 동일 스키마로 실시간 Gemini 분석 실행
  - GET  /api/review-log  : eval/human_review_log.json 조회
  - POST /api/review-log  : eval/human_review_log.json에 atomic 추가 저장 후 최신 배열 반환
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"
REVIEW_LOG_PATH = ROOT_DIR / "eval" / "human_review_log.json"

ALLOWED_MODELS = ["gemini-3.8-flash", "gemini-4-hydrogen"]
MAX_V2_CARDS = 30
DEFAULT_MAX_ITEMS = 20

MODEL_PRICING_USD_PER_M = {
    "gemini-3.8-flash": {"input": 0.30, "output": 2.50},
    "gemini-4-hydrogen": {"input": 0.50, "output": 3.00},
}
KRW_PER_USD = 1400

_LOG_LOCK = threading.Lock()


def _load_dotenv_runtime() -> None:
    """프로젝트 루트의 .env 파일을 런타임 환경변수로 로드합니다 (값은 절대 출력하지 않음)."""
    env_path = ROOT_DIR / ".env"
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        pass


def _get_api_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"-\s*\n\s*", "", str(text))
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"[•◦▪●–—▽∇∆\uf0b7\uf0a7]", " ", s)
    s = re.sub(r"(?:^|\s)[o\-*]\s+", " ", s)
    s = re.sub(r"[^\w\s.%℃°/+-]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _compute_normalized_hash(title: str, description: str) -> str:
    payload = f"{_normalize_text(title)}||{_normalize_text(description)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _normalize_card(raw: Any, default_version: str) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        raw = {}
    req_id = str(raw.get("req_id") or "").strip()
    title = str(raw.get("title") or req_id).strip()
    description = str(raw.get("description") or "").strip()
    params = raw.get("parameters")
    trace_refs = raw.get("trace_refs")
    return {
        "req_id": req_id,
        "source_doc": str(raw.get("source_doc") or "uploaded_crs").strip(),
        "version": str(raw.get("version") or default_version),
        "domain": str(raw.get("domain") or "BSW").strip(),
        "section": str(raw.get("section") or "General").strip(),
        "title": title,
        "description": description,
        "parameters": [str(p) for p in params] if isinstance(params, list) else [],
        "asil": str(raw.get("asil") or "").strip(),
        "parent_crs_id": str(raw.get("parent_crs_id") or "").strip(),
        "verification": str(raw.get("verification") or "").strip(),
        "status": str(raw.get("status") or "valid").strip().lower(),
        "trace_refs": [str(r) for r in trace_refs] if isinstance(trace_refs, list) else [],
        "normalized_hash": raw.get("normalized_hash") or _compute_normalized_hash(title, description),
    }


def _parse_json_with_recovery(raw_text: str) -> Any:
    if not raw_text or not isinstance(raw_text, str):
        raise ValueError("Empty response from Gemini API")
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            sliced = cleaned[start : end + 1]
            try:
                return json.loads(sliced)
            except json.JSONDecodeError:
                repaired = re.sub(r",\s*([}\]])", r"\1", sliced)
                return json.loads(repaired)
        raise ValueError("Failed to parse JSON from Gemini response")


def _call_gemini_json(api_key: str, model: str, system_prompt: str, user_prompt: str) -> Tuple[Any, Dict[str, int]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model, safe='')}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1,
            "thinkingConfig": {"thinkingBudget": 512},
        },
    }
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=55) as resp:
            resp_json = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Gemini API HTTP {e.code}: {err_body}") from e

    parts = (((resp_json.get("candidates") or [{}])[0].get("content") or {}).get("parts")) or []
    raw_text = ""
    for p in parts:
        if isinstance(p, dict) and isinstance(p.get("text"), str) and not p.get("thought"):
            raw_text = p["text"]
            break
    if not raw_text and parts and isinstance(parts[-1], dict):
        raw_text = str(parts[-1].get("text") or "")

    usage_meta = resp_json.get("usageMetadata") or {}
    usage = {
        "prompt_tokens": int(usage_meta.get("promptTokenCount") or 0),
        "output_tokens": int(usage_meta.get("candidatesTokenCount") or 0),
        "thoughts_tokens": int(usage_meta.get("thoughtsTokenCount") or 0),
    }
    return _parse_json_with_recovery(raw_text), usage


def _run_deterministic_diff(
    v1_cards: List[Dict[str, Any]], v2_cards: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int]:
    v1_map = {c["req_id"]: c for c in v1_cards}
    v2_map = {c["req_id"]: c for c in v2_cards}

    diff_items: List[Dict[str, Any]] = []
    modified_candidates: List[Dict[str, Any]] = []
    hash_exact_skipped = 0

    for req_id, c2 in v2_map.items():
        if req_id not in v1_map:
            if c2["status"] != "obsolete":
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "ADDED",
                        "method": "deterministic_id",
                        "domain": c2["domain"],
                        "source_doc": c2["source_doc"],
                        "title": c2["title"],
                        "v1_title": "",
                        "v1_desc": "",
                        "v2_title": c2["title"],
                        "v2_desc": c2["description"],
                        "change_summary": "신규 수주 CRS(v2)에서 새로 추가된 요구사항",
                    }
                )
        else:
            c1 = v1_map[req_id]
            if c1["status"] != "obsolete" and c2["status"] == "obsolete":
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "DELETED",
                        "method": "deterministic_obsolete",
                        "domain": c1["domain"],
                        "source_doc": c1["source_doc"],
                        "title": c1["title"],
                        "v1_title": c1["title"],
                        "v1_desc": c1["description"],
                        "v2_title": c2["title"],
                        "v2_desc": c2["description"],
                        "change_summary": "신규 CRS(v2)에서 폐기(obsolete)된 요구사항",
                    }
                )
            elif c1["normalized_hash"] == c2["normalized_hash"] and c1["status"] == c2["status"]:
                hash_exact_skipped += 1
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "UNCHANGED",
                        "method": "hash_exact_skip",
                        "domain": c2["domain"],
                        "source_doc": c2["source_doc"],
                        "title": c2["title"],
                        "v1_title": c1["title"],
                        "v1_desc": c1["description"][:320],
                        "v2_title": c2["title"],
                        "v2_desc": "",
                        "change_summary": "기존 CRS(v1)와 동일 (1단계 해시 필터 스킵)",
                    }
                )
            else:
                item = {
                    "req_id": req_id,
                    "status": "MODIFIED",
                    "method": "llm_semantic_diff",
                    "domain": c2["domain"],
                    "source_doc": c2["source_doc"],
                    "title": c2["title"],
                    "v1_title": c1["title"],
                    "v1_desc": c1["description"],
                    "v2_title": c2["title"],
                    "v2_desc": c2["description"],
                    "change_summary": "요구사항 내용 변경 감지",
                }
                diff_items.append(item)
                modified_candidates.append(item)

    for req_id, c1 in v1_map.items():
        if req_id not in v2_map and c1["status"] != "obsolete":
            diff_items.append(
                {
                    "req_id": req_id,
                    "status": "DELETED",
                    "method": "deterministic_removed",
                    "domain": c1["domain"],
                    "source_doc": c1["source_doc"],
                    "title": c1["title"],
                    "v1_title": c1["title"],
                    "v1_desc": c1["description"],
                    "v2_title": "",
                    "v2_desc": "",
                    "change_summary": "신규 CRS(v2)에서 삭제된 요구사항",
                }
            )

    return diff_items, modified_candidates, hash_exact_skipped


def _review_status_for_crs(crs_id: str, critical_set: set, major_set: set) -> str:
    if crs_id in critical_set:
        return "[보류 / 고객 Q&A 확인 필요]"
    if crs_id in major_set:
        return "[주의 / Q&A 검토 권장]"
    return "검토 대기"


def _estimate_cost_krw(model: str, prompt_tokens: int, output_tokens: int, thoughts_tokens: int) -> float:
    rate = MODEL_PRICING_USD_PER_M.get(model, MODEL_PRICING_USD_PER_M["gemini-3.8-flash"])
    usd = (prompt_tokens / 1_000_000) * rate["input"] + (
        (output_tokens + thoughts_tokens) / 1_000_000
    ) * rate["output"]
    return round(usd * KRW_PER_USD, 2)


def _handle_analyze(body: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    started = time.perf_counter()

    target_ecu = str(body.get("target_ecu") or "Automotive ECU").strip()
    model = str(body.get("model") or "gemini-3.8-flash").strip()
    try:
        max_items = min(max(int(body.get("max_items") or DEFAULT_MAX_ITEMS), 1), MAX_V2_CARDS)
    except (TypeError, ValueError):
        max_items = DEFAULT_MAX_ITEMS

    if model not in ALLOWED_MODELS:
        return 400, {
            "ok": False,
            "error": f"허용되지 않은 모델입니다: {model}. 허용 모델: {', '.join(ALLOWED_MODELS)}",
        }

    raw_v2 = body.get("v2_cards")
    if not isinstance(raw_v2, list) or len(raw_v2) == 0:
        return 400, {"ok": False, "error": "v2_cards 배열이 비어 있거나 올바르지 않습니다."}

    if len(raw_v2) > MAX_V2_CARDS:
        return 400, {
            "ok": False,
            "error": f"실시간 분석은 최대 {MAX_V2_CARDS}건까지만 지원합니다 (요청: {len(raw_v2)}건).",
        }

    api_key = _get_api_key()
    if not api_key:
        return 503, {
            "ok": False,
            "error": "서버에 GEMINI_API_KEY 환경변수가 설정되지 않았습니다. 프로젝트 루트 .env에 키를 설정한 뒤 다시 시도해 주세요.",
        }

    raw_v1 = body.get("v1_cards") if isinstance(body.get("v1_cards"), list) else []
    v1_cards = [c for c in (_normalize_card(x, "v1") for x in raw_v1) if c["req_id"]]
    v2_cards = [c for c in (_normalize_card(x, "v2") for x in raw_v2) if c["req_id"]]

    if not v2_cards:
        return 400, {"ok": False, "error": "유효한 req_id를 가진 v2_cards 항목이 없습니다."}

    v1_map = {c["req_id"]: c for c in v1_cards}
    v2_map = {c["req_id"]: c for c in v2_cards}

    diff_items, modified_candidates, hash_exact_skipped = _run_deterministic_diff(v1_cards, v2_cards)

    total_prompt_tokens = 0
    total_output_tokens = 0
    total_thoughts_tokens = 0
    api_calls = 0

    # Call 1: Module A + Module B semantic summary
    call1_system = "\n".join(
        [
            f"당신은 자동차 전장({target_ecu}) ASPICE/ISO 26262 요구사항 검증 수석 엔지니어입니다.",
            "반드시 유효한 JSON 객체만 출력하세요.",
            "1) conflicts: v2 요구사항들 사이에서 수치·시간·안전동작·모드·인터페이스가 상호 배타적으로 충돌하는 실제 모순 쌍만 검출하세요.",
            "2) modified_analyses: MODIFIED 후보 각각에 대해 단순 문구 수정(is_semantic_change: false)인지 실질 의미 변경(true)인지 판정하고 한국어 1문장 change_summary를 작성하세요.",
        ]
    )
    call1_user = json.dumps(
        {
            "target_ecu": target_ecu,
            "v2_requirements": [
                {
                    "req_id": c["req_id"],
                    "domain": c["domain"],
                    "source_doc": c["source_doc"],
                    "title": c["title"],
                    "description": c["description"],
                    "parameters": c["parameters"],
                    "asil": c["asil"],
                }
                for c in v2_cards
            ],
            "modified_candidates": [
                {
                    "req_id": m["req_id"],
                    "v1_title": m["v1_title"],
                    "v1_desc": m["v1_desc"],
                    "v2_title": m["v2_title"],
                    "v2_desc": m["v2_desc"],
                }
                for m in modified_candidates
            ],
            "output_schema": {
                "conflicts": [
                    {
                        "id_a": "string",
                        "id_b": "string",
                        "conflict_type": "string",
                        "severity": "Critical | Major | Minor",
                        "summary": "string",
                        "reasoning": "string",
                        "customer_qa_draft": "string",
                    }
                ],
                "modified_analyses": [
                    {"req_id": "string", "is_semantic_change": True, "change_summary": "string"}
                ],
            },
        },
        ensure_ascii=False,
        indent=2,
    )

    parsed1, usage1 = _call_gemini_json(api_key, model, call1_system, call1_user)
    api_calls += 1
    total_prompt_tokens += usage1["prompt_tokens"]
    total_output_tokens += usage1["output_tokens"]
    total_thoughts_tokens += usage1["thoughts_tokens"]

    raw_conflicts = parsed1.get("conflicts") if isinstance(parsed1, dict) else []
    raw_mod_analyses = parsed1.get("modified_analyses") if isinstance(parsed1, dict) else []
    mod_map = {
        str(m.get("req_id") or ""): m for m in (raw_mod_analyses or []) if isinstance(m, dict)
    }

    for item in diff_items:
        if item["status"] == "MODIFIED":
            analysis = mod_map.get(item["req_id"])
            if analysis:
                if analysis.get("is_semantic_change") is False:
                    item["status"] = "UNCHANGED"
                    item["method"] = "llm_semantic_skip"
                    item["change_summary"] = str(
                        analysis.get("change_summary") or "단순 문구/포맷 변경 (실질 의미 동일)"
                    )
                elif analysis.get("change_summary"):
                    item["change_summary"] = str(analysis["change_summary"])

    conflicts: List[Dict[str, Any]] = []
    critical_set: set = set()
    major_set: set = set()

    for idx, c in enumerate(raw_conflicts or []):
        if not isinstance(c, dict):
            continue
        id_a = str(c.get("id_a") or "").strip()
        id_b = str(c.get("id_b") or "").strip()
        if not id_a or not id_b or id_a == id_b:
            continue
        card_a = v2_map.get(id_a) or v1_map.get(id_a) or {}
        card_b = v2_map.get(id_b) or v1_map.get(id_b) or {}
        severity = c.get("severity") if c.get("severity") in {"Critical", "Major", "Minor"} else "Major"
        if severity == "Critical":
            critical_set.update([id_a, id_b])
        elif severity == "Major":
            major_set.update([id_a, id_b])
        conflicts.append(
            {
                "pair_index": idx,
                "id_a": id_a,
                "id_b": id_b,
                "reasoning": str(c.get("reasoning") or ""),
                "is_conflict": True,
                "conflict_type": str(c.get("conflict_type") or "요구사항 충돌"),
                "severity": severity,
                "summary": str(c.get("summary") or ""),
                "customer_qa_draft": str(c.get("customer_qa_draft") or ""),
                "doc_a": card_a.get("source_doc", ""),
                "doc_b": card_b.get("source_doc", ""),
                "title_a": card_a.get("title", id_a),
                "title_b": card_b.get("title", id_b),
                "desc_a": card_a.get("description", ""),
                "desc_b": card_b.get("description", ""),
            }
        )

    counts = {"UNCHANGED": 0, "MODIFIED": 0, "ADDED": 0, "DELETED": 0}
    for d in diff_items:
        if d["status"] in counts:
            counts[d["status"]] += 1

    res_a = {
        "candidate_pairs_checked": len(v2_cards) * (len(v2_cards) - 1) // 2,
        "conflicts_count": len(conflicts),
        "conflicts": conflicts,
        "critical_crs_ids": sorted(critical_set),
        "major_crs_ids": sorted(major_set - critical_set),
    }
    res_b = {
        "summary": {
            "v1_total": len(v1_cards),
            "v2_total": len(v2_cards),
            "hash_exact_skipped": hash_exact_skipped,
            "llm_candidates_checked": len(modified_candidates),
            "dedup_ratio_pct": round(counts["UNCHANGED"] / max(len(v2_cards), 1) * 100, 1),
            "counts": counts,
        },
        "diff_items": diff_items,
        "srs_impacts": [],
    }

    # Call 2: Module C V-Model 4 specs + RTM
    target_ids = [
        d["req_id"] for d in diff_items if d["status"] in {"MODIFIED", "ADDED"}
    ][:max_items]
    target_cards = [v2_map[rid] for rid in target_ids if rid in v2_map]

    syrs: List[Dict[str, Any]] = []
    srs: List[Dict[str, Any]] = []
    syrts: List[Dict[str, Any]] = []
    srts: List[Dict[str, Any]] = []
    rtm: List[Dict[str, Any]] = []

    if target_cards:
        call2_system = "\n".join(
            [
                f"당신은 자동차 전장({target_ecu}) ASPICE V-모델 사양서(SyRS, SRS, SyRTS, SRTS) 및 추적성 매트릭스(RTM) 작성 전문가입니다.",
                "반드시 유효한 JSON 객체만 출력하세요.",
                "- 입력된 target_crs 모든 항목에 대해 SyRS 1건, SRS 1건, SyRTS 1건, SRTS 2건, RTM 1건을 생성하세요.",
                "- 원문의 수치·단위·진단코드·ASIL 등급을 그대로 보존하고 parent_crs_id/target_req_id 추적성을 100% 일치시키세요.",
                "- review_status는 입력된 expected_review_status 값을 그대로 사용하세요.",
            ]
        )
        call2_user = json.dumps(
            {
                "target_ecu": target_ecu,
                "target_crs": [
                    {
                        "req_id": c["req_id"],
                        "domain": c["domain"],
                        "source_doc": c["source_doc"],
                        "title": c["title"],
                        "description": c["description"],
                        "parameters": c["parameters"],
                        "asil": c["asil"] or "QM",
                        "expected_review_status": _review_status_for_crs(
                            c["req_id"], critical_set, major_set
                        ),
                    }
                    for c in target_cards
                ],
                "output_schema": {
                    "syrs": [
                        {
                            "req_id": "SyRS-...",
                            "parent_crs_id": "string",
                            "domain": "string",
                            "title": "string",
                            "description": "string",
                            "parameters": ["string"],
                            "asil": "string",
                            "verification": "string",
                            "source_doc": "string",
                            "review_status": "string",
                        }
                    ],
                    "srs": [
                        {
                            "req_id": "SRS-...",
                            "parent_syrs_id": "SyRS-...",
                            "parent_crs_id": "string",
                            "domain": "string",
                            "title": "string",
                            "description": "string",
                            "parameters": ["string"],
                            "asil": "string",
                            "verification": "string",
                            "source_doc": "string",
                            "review_status": "string",
                        }
                    ],
                    "syrts": [
                        {
                            "test_id": "SyRTS-...",
                            "target_req_id": "SyRS-...",
                            "parent_crs_id": "string",
                            "domain": "string",
                            "title": "string",
                            "test_type": "string",
                            "precondition": "string",
                            "input_condition": "string",
                            "expected_result": "string",
                            "review_status": "string",
                        }
                    ],
                    "srts": [
                        {
                            "test_id": "SRTS-...",
                            "target_req_id": "SRS-...",
                            "parent_crs_id": "string",
                            "domain": "string",
                            "title": "string",
                            "test_type": "string",
                            "precondition": "string",
                            "input_condition": "string",
                            "expected_result": "string",
                            "review_status": "string",
                        }
                    ],
                    "rtm": [
                        {
                            "crs_id": "string",
                            "crs_source_doc": "string",
                            "domain": "string",
                            "title_ko": "string",
                            "syrs_id": "SyRS-...",
                            "srs_id": "SRS-...",
                            "syrts_id": "SyRTS-...",
                            "srts_ids": ["SRTS-...-01", "SRTS-...-02"],
                            "asil": "string",
                            "review_status": "string",
                        }
                    ],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        parsed2, usage2 = _call_gemini_json(api_key, model, call2_system, call2_user)
        api_calls += 1
        total_prompt_tokens += usage2["prompt_tokens"]
        total_output_tokens += usage2["output_tokens"]
        total_thoughts_tokens += usage2["thoughts_tokens"]

        if isinstance(parsed2, dict):
            syrs = parsed2.get("syrs") if isinstance(parsed2.get("syrs"), list) else []
            srs = parsed2.get("srs") if isinstance(parsed2.get("srs"), list) else []
            syrts = parsed2.get("syrts") if isinstance(parsed2.get("syrts"), list) else []
            srts = parsed2.get("srts") if isinstance(parsed2.get("srts"), list) else []
            rtm = parsed2.get("rtm") if isinstance(parsed2.get("rtm"), list) else []

        for row in [*syrs, *srs, *syrts, *srts]:
            if isinstance(row, dict):
                row["review_status"] = _review_status_for_crs(
                    str(row.get("parent_crs_id") or ""), critical_set, major_set
                )
        for row in rtm:
            if isinstance(row, dict):
                row["review_status"] = _review_status_for_crs(
                    str(row.get("crs_id") or ""), critical_set, major_set
                )

    hold_qa_count = sum(1 for r in rtm if isinstance(r, dict) and "보류" in str(r.get("review_status") or ""))
    res_c = {
        "summary": {
            "target_crs_count": len(target_cards),
            "syrs_count": len(syrs),
            "srs_count": len(srs),
            "syrts_count": len(syrts),
            "srts_count": len(srts),
            "hold_qa_count": hold_qa_count,
        },
        "syrs": syrs,
        "srs": srs,
        "syrts": syrts,
        "srts": srts,
        "rtm": rtm,
    }

    elapsed_sec = round(time.perf_counter() - started, 1)
    est_cost_krw = _estimate_cost_krw(
        model, total_prompt_tokens, total_output_tokens, total_thoughts_tokens
    )

    return 200, {
        "target_ecu": target_ecu,
        "v1_cards": v1_cards,
        "v2_cards": v2_cards,
        "res_a": res_a,
        "res_b": res_b,
        "res_c": res_c,
        "model": model,
        "elapsed_sec": elapsed_sec,
        "est_cost_krw": est_cost_krw,
        "api_stats": {
            "api_calls": api_calls,
            "cache_hits": 0,
            "prompt_tokens": total_prompt_tokens,
            "output_tokens": total_output_tokens,
            "thoughts_tokens": total_thoughts_tokens,
        },
        "is_snapshot": False,
    }


def _read_review_logs() -> List[Dict[str, Any]]:
    if not REVIEW_LOG_PATH.is_file():
        return []
    try:
        data = json.loads(REVIEW_LOG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _append_review_log_atomic(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    with _LOG_LOCK:
        logs = _read_review_logs()
        logs.append(entry)
        REVIEW_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(REVIEW_LOG_PATH.parent), prefix=".human_review_log_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_f:
                json.dump(logs, tmp_f, ensure_ascii=False, indent=2)
            os.replace(tmp_name, REVIEW_LOG_PATH)
        except Exception:
            if os.path.exists(tmp_name):
                try:
                    os.remove(tmp_name)
                except OSError:
                    pass
            raise
        return logs


class VSpecWebHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status_code: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Optional[Any]:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            return None
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "api_configured": bool(_get_api_key()),
                    "runtime": "local-python",
                    "allowed_models": ALLOWED_MODELS,
                },
            )
            return

        if parsed.path == "/api/review-log":
            logs = _read_review_logs()
            self._send_json(200, {"ok": True, "logs": logs})
            return

        super().do_GET()

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        body = self._read_json_body()
        if body is None or not isinstance(body, dict):
            self._send_json(400, {"ok": False, "error": "유효한 JSON 객체 본문이 필요합니다."})
            return

        if parsed.path == "/api/analyze":
            try:
                status_code, result = _handle_analyze(body)
                self._send_json(status_code, result)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": f"분석 처리 중 오류: {exc}"})
            return

        if parsed.path == "/api/review-log":
            try:
                logs = _append_review_log_atomic(body)
                self._send_json(200, {"ok": True, "logs": logs})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": f"검수 로그 저장 실패: {exc}"})
            return

        self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {parsed.path}"})


def main() -> None:
    _load_dotenv_runtime()
    parser = argparse.ArgumentParser(description="V-SPEC 로컬 웹 미리보기 개발 서버")
    parser.add_argument("--host", default="127.0.0.1", help="바인드 호스트 (기본: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="포트 번호 (기본: 8000)")
    args = parser.parse_args()

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.host, args.port), VSpecWebHandler)
    print(f"[V-SPEC] Local web server running at http://{args.host}:{args.port}")
    print(f"[V-SPEC] Static dir: {PUBLIC_DIR}")
    print(f"[V-SPEC] GEMINI_API_KEY configured: {bool(_get_api_key())}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[V-SPEC] Shutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
