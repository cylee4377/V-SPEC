"""
모듈 B: 기존 CRS(v1) 대비 신규 CRS(v2) 변경분(Diff) 및 기존 SRS 영향도 분석기

2단계 파이프라인:
1. 결정론적 1단계 필터 (LLM 호출 0회):
   - normalized_hash + status 완전 일치 -> 즉시 UNCHANGED
   - v1(valid) -> v2(obsolete) 또는 v2 미존재 -> DELETED
   - v1 미존재(valid) -> ADDED
2. 2단계 Gemini API 배치 비교 (8건 단위 Batch JSON):
   - 해시가 다른 공통 ID 후보군만 LLM에 투입해 UNCHANGED(표현/포맷 차이) vs MODIFIED(실질 변경) 정밀 판별
3. 기존 BMS_SRS_v1.0.docx 영향도(Impact Analysis):
   - MODIFIED -> Modify, DELETED -> Deprecated_Review 자동 매핑
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional

from src.llm_client import GeminiClient

_DIFF_SYSTEM_INSTRUCTION = """당신은 자동차 BMS 사양서 개정 검토 전문가입니다.
동일 요구사항 ID의 기존 버전(v1)과 신규 버전(v2)을 비교해 **실질적인 기능·조건·수치 변경(MODIFIED)**인지,
아니면 **단순 표현·포맷·매크로명·그림 캡션 차이(UNCHANGED)**인지 판별하세요.

[판별 기준]
- UNCHANGED: 오타 수정, 매크로명 변경(예: halcogen -> ti-halcogen), 불릿/기호/따옴표/캡션 차이, 문장 구조만 다르고 기술적 요구사항 의미가 동일한 경우
- MODIFIED: 수치/임계값/주기 변경, 새로운 조건/제약 추가 또는 삭제, 동작 로직·인터페이스·저장 조건이 실질적으로 바뀐 경우

반드시 아래 JSON 스키마만 출력하세요:
{
  "results": [
    {
      "req_id": "...",
      "status": "UNCHANGED | MODIFIED",
      "change_summary": "변경 핵심 요약 (한국어 1문장, UNCHANGED면 '표현/포맷 차이만 존재')"
    }
  ]
}"""


def analyze_diff(
    v1_cards: List[Dict],
    v2_cards: List[Dict],
    baseline_srs_cards: List[Dict],
    llm_client: Optional[GeminiClient] = None,
    batch_size: int = 8,
    model_override: Optional[str] = None,
) -> Dict:
    """
    모듈 B 메인 실행 함수: v1 ↔ v2 Diff 분류 + 기존 BMS_SRS_v1.0 영향도 매핑.
    """
    v1_map = {c["req_id"]: c for c in v1_cards}
    v2_map = {c["req_id"]: c for c in v2_cards}

    diff_items: List[Dict] = []
    llm_candidates: List[Dict] = []

    exact_skip_count = 0

    for req_id, c2 in v2_map.items():
        if req_id not in v1_map:
            if c2.get("status", "valid") != "obsolete":
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "ADDED",
                        "method": "deterministic_id",
                        "domain": c2.get("domain", ""),
                        "source_doc": c2.get("source_doc", ""),
                        "title": c2.get("title", ""),
                        "change_summary": "신규 수주 CRS(v2)에서 새로 추가된 요구사항",
                    }
                )
        else:
            c1 = v1_map[req_id]
            s1, s2 = c1.get("status", "valid"), c2.get("status", "valid")
            if s1 != "obsolete" and s2 == "obsolete":
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "DELETED",
                        "method": "deterministic_obsolete",
                        "domain": c1.get("domain", ""),
                        "source_doc": c2.get("source_doc", ""),
                        "title": c1.get("title", ""),
                        "change_summary": "신규 CRS(v2)에서 폐기(obsolete) 처리됨",
                    }
                )
            elif c1.get("normalized_hash") == c2.get("normalized_hash") and s1 == s2:
                exact_skip_count += 1
                diff_items.append(
                    {
                        "req_id": req_id,
                        "status": "UNCHANGED",
                        "method": "hash_exact_skip",
                        "domain": c2.get("domain", ""),
                        "source_doc": c2.get("source_doc", ""),
                        "title": c2.get("title", ""),
                        "change_summary": "기존 CRS(v1)와 동일 (1단계 해시 필터 스킵)",
                    }
                )
            else:
                llm_candidates.append({"req_id": req_id, "v1": c1, "v2": c2})

    for req_id, c1 in v1_map.items():
        if req_id not in v2_map and c1.get("status", "valid") != "obsolete":
            diff_items.append(
                {
                    "req_id": req_id,
                    "status": "DELETED",
                    "method": "deterministic_removed",
                    "domain": c1.get("domain", ""),
                    "source_doc": c1.get("source_doc", ""),
                    "title": c1.get("title", ""),
                    "change_summary": "신규 CRS(v2)에서 삭제된 요구사항",
                }
            )

    # 2단계: 변경 후보군만 배치(batch_size)로 Gemini API 정밀 비교
    if llm_candidates and llm_client is not None:
        for start in range(0, len(llm_candidates), batch_size):
            batch = llm_candidates[start : start + batch_size]
            payload = [
                {
                    "req_id": b["req_id"],
                    "v1_title": b["v1"].get("title", ""),
                    "v1_description": b["v1"].get("description", "")[:900],
                    "v2_title": b["v2"].get("title", ""),
                    "v2_description": b["v2"].get("description", "")[:900],
                }
                for b in batch
            ]
            prompt = (
                "다음 v1/v2 요구사항 쌍들의 실질적 변경 여부를 JSON으로 분류하세요.\n"
                + json.dumps(payload, ensure_ascii=False, indent=2)
            )
            resp = llm_client.generate_json(
                prompt=prompt,
                system_instruction=_DIFF_SYSTEM_INSTRUCTION,
                namespace="module_b_diff",
                model_override=model_override,
                temperature=0.05,
            )
            res_map = {r.get("req_id"): r for r in (resp.get("results", []) if isinstance(resp, dict) else [])}

            for b in batch:
                rid = b["req_id"]
                r = res_map.get(rid, {})
                status = r.get("status", "MODIFIED")
                if status not in ("UNCHANGED", "MODIFIED"):
                    status = "MODIFIED"
                diff_items.append(
                    {
                        "req_id": rid,
                        "status": status,
                        "method": "llm_semantic_diff",
                        "domain": b["v2"].get("domain", ""),
                        "source_doc": b["v2"].get("source_doc", ""),
                        "title": b["v2"].get("title", ""),
                        "v1_excerpt": b["v1"].get("description", "")[:300],
                        "v2_excerpt": b["v2"].get("description", "")[:300],
                        "change_summary": r.get("change_summary", ""),
                    }
                )
    else:
        # LLM 클라이언트가 없는 오프라인 폴백
        for b in llm_candidates:
            diff_items.append(
                {
                    "req_id": b["req_id"],
                    "status": "MODIFIED",
                    "method": "offline_fallback",
                    "domain": b["v2"].get("domain", ""),
                    "source_doc": b["v2"].get("source_doc", ""),
                    "title": b["v2"].get("title", ""),
                    "change_summary": "텍스트 차이 감지 (오프라인 폴백)",
                }
            )

    # 3단계: 기존 BMS_SRS_v1.0.docx 영향도(Impact Analysis) — MODIFIED & DELETED 모두 매핑
    parent_to_srs: Dict[str, List[str]] = {}
    for sc in baseline_srs_cards:
        pid = sc.get("parent_crs_id", "")
        if pid and pid != "LEGACY-INTERNAL":
            parent_to_srs.setdefault(pid, []).append(sc["req_id"])

    srs_impacts: List[Dict] = []
    for item in diff_items:
        rid = item["req_id"]
        st = item["status"]
        if st in ("MODIFIED", "DELETED") and rid in parent_to_srs:
            srs_impacts.append(
                {
                    "crs_id": rid,
                    "diff_status": st,
                    "impacted_srs_ids": sorted(parent_to_srs[rid]),
                    "action": "Modify" if st == "MODIFIED" else "Deprecated_Review",
                    "change_summary": item.get("change_summary", ""),
                }
            )

    counts = {"UNCHANGED": 0, "MODIFIED": 0, "ADDED": 0, "DELETED": 0}
    for item in diff_items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    total_v2 = max(len(v2_cards), 1)
    return {
        "summary": {
            "v1_total": len(v1_cards),
            "v2_total": len(v2_cards),
            "hash_exact_skipped": exact_skip_count,
            "llm_candidates_checked": len(llm_candidates),
            "dedup_ratio_pct": round(counts["UNCHANGED"] / total_v2 * 100, 1),
            "counts": counts,
        },
        "diff_items": diff_items,
        "srs_impacts": srs_impacts,
    }
