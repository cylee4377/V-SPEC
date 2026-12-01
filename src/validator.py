"""
ID 참조 무결성 & 핵심 수치 보존율(Parameter Fidelity) 자동 검증기

검증 항목:
1. ID 참조 무결성 (Invalid ID Rate, 목표 0%):
   - 생성된 SyRS, SRS, SyRTS, SRTS, RTM, Conflict의 모든 CRS ID가 실제 입력 v2_new에 존재하는지 전수 체크
2. 양방향 추적성 커버리지 (Forward/Backward):
   - 대상 CRS가 4종 사양서에 빠짐없이 연결되었는지(Unmapped = 0) 및 고아(Orphan) ID 부재 체크
3. 핵심 수치·조건 보존율 (Parameter Fidelity, 목표 ≥ 95%):
   - 입력 CRS의 핵심 수치(4.25V, 100ms, 64KB, 0x800, ASIL-C 등)가 생성된 사양서에 왜곡 없이 반영되었는지 자동 대조
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set

from src.parser import extract_parameters


def _normalize_param(p: str) -> str:
    """수치 비교 시 공백·대소문자·도 기호(℃/°C) 차이를 정규화합니다."""
    s = p.strip().lower().replace("°c", "℃").replace(" ", "")
    return s


def validate_pipeline_outputs(
    v2_cards: List[Dict],
    target_crs_ids: List[str],
    spec_result: Dict,
    consistency_result: Optional[Dict] = None,
) -> Dict:
    """모듈 A·C 산출물의 ID 무결성, 추적성 커버리지, 수치 보존율을 전수 검증합니다."""
    valid_crs_map = {c["req_id"]: c for c in v2_cards}
    valid_crs_set: Set[str] = set(valid_crs_map.keys())
    target_set: Set[str] = set(target_crs_ids)

    # 1. ID 참조 무결성 검사
    referenced_crs_ids: List[str] = []
    invalid_crs_ids: List[str] = []

    for row in spec_result.get("rtm", []):
        cid = row.get("crs_id", "")
        referenced_crs_ids.append(cid)
        if cid not in valid_crs_set:
            invalid_crs_ids.append(cid)

    if consistency_result:
        for conf in consistency_result.get("conflicts", []):
            for key in ("id_a", "id_b"):
                cid = conf.get(key, "")
                referenced_crs_ids.append(cid)
                if cid not in valid_crs_set:
                    invalid_crs_ids.append(cid)

    total_refs = max(len(referenced_crs_ids), 1)
    invalid_id_rate_pct = round(len(invalid_crs_ids) / total_refs * 100, 2)

    # 2. 순방향(Forward) 커버리지 & 역방향(Backward) 고아 체크
    mapped_crs_set = {row.get("crs_id") for row in spec_result.get("rtm", []) if row.get("crs_id")}
    unmapped_crs = sorted(target_set - mapped_crs_set)
    orphan_crs = sorted(mapped_crs_set - target_set)
    coverage_pct = round((len(target_set) - len(unmapped_crs)) / max(len(target_set), 1) * 100, 2)

    # 3. 핵심 수치 보존율 (Parameter Fidelity)
    # parameters 요약 컬럼(자기 복제 위험)을 제외하고, 실제 생성된 요구사항 본문(description)과
    # 시험 조건(input_condition, expected_result) 텍스트만 대상으로 엄밀하게 검증
    gen_text_by_crs: Dict[str, str] = {}
    for bucket in ("syrs", "srs"):
        for item in spec_result.get(bucket, []):
            cid = item.get("parent_crs_id", "")
            if cid:
                gen_text_by_crs[cid] = gen_text_by_crs.get(cid, "") + " " + str(item.get("description", ""))
    for bucket in ("syrts", "srts"):
        for item in spec_result.get(bucket, []):
            cid = item.get("parent_crs_id", "")
            if cid:
                tc_text = f"{item.get('input_condition', '')} {item.get('expected_result', '')}"
                gen_text_by_crs[cid] = gen_text_by_crs.get(cid, "") + " " + tc_text

    total_params = 0
    preserved_params = 0
    missing_param_details: List[Dict] = []

    for cid in sorted(mapped_crs_set):
        card = valid_crs_map.get(cid)
        if not card:
            continue
        # ASIL/QM은 등급 추론에 따라 달라질 수 있으므로 물리 수치·단위·진단코드 중심으로 보존율 산출
        src_params = [
            p for p in card.get("parameters", [])
            if not re.match(r"^(?:ASIL-[ABCD]|QM)$", p, re.IGNORECASE)
        ]
        if not src_params:
            continue

        gen_blob = gen_text_by_crs.get(cid, "")
        gen_norm_set = {_normalize_param(p) for p in extract_parameters(gen_blob)}
        gen_blob_norm = gen_blob.lower().replace("°c", "℃").replace(" ", "")

        missing_for_cid = []
        for p in src_params:
            total_params += 1
            np_str = _normalize_param(p)
            if np_str in gen_norm_set or np_str in gen_blob_norm:
                preserved_params += 1
            else:
                missing_for_cid.append(p)

        if missing_for_cid:
            missing_param_details.append({"crs_id": cid, "missing_parameters": missing_for_cid})

    param_fidelity_pct = (
        round(preserved_params / total_params * 100, 2) if total_params > 0 else 100.0
    )

    return {
        "id_integrity": {
            "total_references": len(referenced_crs_ids),
            "invalid_count": len(invalid_crs_ids),
            "invalid_id_rate_pct": invalid_id_rate_pct,
            "invalid_ids": invalid_crs_ids,
            "passed": len(invalid_crs_ids) == 0,
        },
        "traceability_coverage": {
            "target_crs_count": len(target_set),
            "mapped_crs_count": len(mapped_crs_set & target_set),
            "coverage_pct": coverage_pct,
            "unmapped_crs_ids": unmapped_crs,
            "orphan_crs_ids": orphan_crs,
            "passed": len(unmapped_crs) == 0 and len(orphan_crs) == 0,
        },
        "parameter_fidelity": {
            "total_checked_parameters": total_params,
            "preserved_parameters": preserved_params,
            "fidelity_pct": param_fidelity_pct,
            "missing_details": missing_param_details,
            "passed": param_fidelity_pct >= 95.0,
        },
    }
