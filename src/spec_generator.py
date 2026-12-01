"""
모듈 C: 4종 하위 사양서(SyRS · SRS · SyRTS · SRTS) 및 양방향 추적성(RTM) 자동 생성기

특징:
- ADDED 및 MODIFIED CRS 항목을 5건 단위 Batch JSON으로 Gemini API 호출
- 생성 시점 부모 ID 강제 바인딩(Generation-time Linking)으로 100% 추적성 확보
- 모듈 A에서 Critical 모순으로 판정된 CRS 항목은 '[보류 / 고객 Q&A 확인 필요]' 자동 태깅 (M1 -> M3 연계)
- 입력 CRS의 핵심 수치·단위·진단코드(parameters)를 SyRS·SRS·시험사양서에 원문 그대로 보존하도록 강제
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from typing import Dict, List, Optional, Set

from src.llm_client import GeminiClient
from src.rag_store import HybridRAGStore

_DOMAIN_CODE = {
    "BSW": "BSW",
    "CAN": "CAN",
    "Warning": "WRN",
    "Diagnostics": "DIAG",
    "Failsafe": "FS",
    "NFR": "NFR",
}

_SPEC_SYSTEM_INSTRUCTION = """당신은 ASPICE 및 ISO 26262 기반 전기차 고전압 BMS 제어기 수석 사양 엔지니어입니다.
입력으로 주어지는 고객요구사양서(CRS) 항목들을 바탕으로, 우리 회사 표준 사양서(BMS_SRS_v1.0) 문체("~해야 한다")에 맞춰
아래 4종 하위 사양서 초안을 한국어로 작성하세요:
1. SyRS (시스템 요구사양서): 제품 전체(HW+SW) 관점의 동작·성능·안전 요구사항
2. SRS (SW 요구사양서): 소프트웨어 상태머신·태스크·알고리즘·진단 관점의 상세 요구사항
3. SyRTS (시스템 시험사양서): HILS/벤치 장비 기반 시스템 검증 테스트 케이스 1건
4. SRTS (SW 시험사양서): SW 단위/통합 테스트 케이스 2건 (정상 또는 경계값 1건 + 고장 주입 1건)

[필수 준수 규칙]
- 입력 CRS의 `parameters` 목록에 포함된 모든 핵심 수치·단위·진단코드(예: 4.25V, 100ms, 64KB, 0x800, ASIL-C 등)를 절대 누락하거나 임의로 변경하지 말고 SyRS, SRS, 시험사양서에 그대로 명시하세요.
- `parent_crs_id`는 입력으로 주어진 `req_id`를 한 글자도 바꾸지 말고 그대로 복사하세요.

반드시 아래 JSON 스키마만 출력하세요:
{
  "items": [
    {
      "parent_crs_id": "입력 req_id 그대로",
      "title_ko": "한국어 세부 항목명 (15자 내외)",
      "asil": "QM | ASIL-B | ASIL-C",
      "verification": "SW Test | HILS Test | Fault Inj. | Review | Analysis",
      "parameters_summary": "핵심 수치/조건 요약 (입력 수치 모두 포함)",
      "syrs_description": "시스템 레벨 요구사항 내용 (~해야 한다.)",
      "srs_description": "SW 레벨 상세 요구사항 내용 (~해야 한다.)",
      "syrts_case": {
        "test_type": "HILS/시스템 정상·고장 검증",
        "precondition": "사전 조건",
        "input_condition": "입력 조건 (핵심 수치 포함)",
        "expected_result": "기대 결과 (핵심 수치 포함)"
      },
      "srts_cases": [
        {
          "test_type": "정상/경계값",
          "precondition": "사전 조건",
          "input_condition": "입력 조건",
          "expected_result": "기대 결과"
        },
        {
          "test_type": "고장 주입(Fault Injection)",
          "precondition": "사전 조건",
          "input_condition": "고장 입력 조건",
          "expected_result": "안전 동작 기대 결과"
        }
      ]
    }
  ]
}"""


def generate_specs_and_rtm(
    target_crs_cards: List[Dict],
    llm_client: GeminiClient,
    critical_crs_ids: Optional[Set[str]] = None,
    major_crs_ids: Optional[Set[str]] = None,
    baseline_srs_rag: Optional[HybridRAGStore] = None,
    batch_size: int = 5,
    max_items: Optional[int] = None,
    model_override: Optional[str] = None,
) -> Dict:
    """
    모듈 C 메인 실행 함수: 대상 CRS 목록 -> SyRS, SRS, SyRTS, SRTS 4종 초안 + 양방향 RTM 생성.
    """
    crit_set = set(critical_crs_ids or [])
    major_set = set(major_crs_ids or [])
    work_cards = target_crs_cards[:max_items] if max_items else list(target_crs_cards)

    syrs_list: List[Dict] = []
    srs_list: List[Dict] = []
    syrts_list: List[Dict] = []
    srts_list: List[Dict] = []
    rtm_list: List[Dict] = []

    domain_counters: Dict[str, int] = {}

    batches = [work_cards[s : s + batch_size] for s in range(0, len(work_cards), batch_size)]

    def _run_spec_batch(batch: List[Dict]):
        payload = []
        for card in batch:
            ref_snippets = []
            if baseline_srs_rag is not None:
                hits = baseline_srs_rag.search(
                    f"{card.get('title', '')} {card.get('description', '')}",
                    top_k=2,
                )
                ref_snippets = [
                    f"{h['req_id']} ({h.get('title', '')}): {h.get('description', '')[:120]}"
                    for h, _ in hits
                ]
            payload.append(
                {
                    "req_id": card["req_id"],
                    "domain": card.get("domain", "BSW"),
                    "source_doc": card.get("source_doc", ""),
                    "title": card.get("title", ""),
                    "description": card.get("description", "")[:900],
                    "parameters": card.get("parameters", []),
                    "asil_hint": card.get("asil", ""),
                    "reference_srs_style": ref_snippets,
                }
            )
        prompt = (
            "다음 고객요구사양서(CRS) 항목들을 바탕으로 SyRS, SRS, SyRTS, SRTS 4종 초안을 JSON으로 작성하세요.\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
        )
        resp = llm_client.generate_json(
            prompt=prompt,
            system_instruction=_SPEC_SYSTEM_INSTRUCTION,
            namespace="module_c_spec_gen",
            model_override=model_override,
            temperature=0.15,
        )
        return batch, (resp.get("items", []) if isinstance(resp, dict) else [])

    with ThreadPoolExecutor(max_workers=5) as ex:
        batch_outputs = list(ex.map(_run_spec_batch, batches))

    for batch, gen_items in batch_outputs:
        gen_map = {it.get("parent_crs_id"): it for it in gen_items if isinstance(it, dict)}

        for idx, card in enumerate(batch):
            crs_id = card["req_id"]
            # parent_crs_id 매칭 우선, 누락 시 순서 폴백 후 프로그램적으로 crs_id 강제 바인딩
            g = gen_map.get(crs_id)
            if g is None and idx < len(gen_items):
                g = gen_items[idx]
            if g is None:
                g = {
                    "title_ko": card.get("title", crs_id)[:30],
                    "asil": card.get("asil") or "ASIL-B",
                    "verification": "SW Test",
                    "parameters_summary": ", ".join(card.get("parameters", [])) or "해당 없음",
                    "syrs_description": f"{card.get('description', '')[:300]} (자동 초안 폴백)",
                    "srs_description": f"{card.get('description', '')[:300]} (자동 초안 폴백)",
                    "syrts_case": {
                        "test_type": "HILS 검증",
                        "precondition": "BMS 정상 기동 상태",
                        "input_condition": ", ".join(card.get("parameters", [])) or "요구 조건 인가",
                        "expected_result": "시스템 요구사항 충족 확인",
                    },
                    "srts_cases": [
                        {
                            "test_type": "정상/경계값",
                            "precondition": "SW 초기화 완료",
                            "input_condition": ", ".join(card.get("parameters", [])) or "정상 입력",
                            "expected_result": "정상 동작 확인",
                        }
                    ],
                }

            dom = card.get("domain", "BSW")
            dcode = _DOMAIN_CODE.get(dom, "GEN")
            domain_counters[dcode] = domain_counters.get(dcode, 0) + 1
            seq = domain_counters[dcode]

            syrs_id = f"SyRS-{dcode}-{seq:03d}"
            srs_id = f"SRS-{dcode}-{seq:03d}"
            syrts_id = f"SyRTS-{dcode}-{seq:03d}-01"

            # M1 -> M3 안전 연계: Critical은 [보류], Major는 [주의] 태그 자동 부착
            if crs_id in crit_set:
                review_status = "[보류 / 고객 Q&A 확인 필요]"
            elif crs_id in major_set:
                review_status = "[주의 / Q&A 검토 권장]"
            else:
                review_status = "초안 생성 완료"

            title_ko = g.get("title_ko", card.get("title", crs_id))
            asil = g.get("asil") or card.get("asil") or "QM"
            verif = g.get("verification") or "SW Test"
            params_str = g.get("parameters_summary") or ", ".join(card.get("parameters", [])) or "-"
            source_ref = card.get("source_doc", "")

            syrs_list.append(
                {
                    "req_id": syrs_id,
                    "parent_crs_id": crs_id,
                    "domain": dom,
                    "title": title_ko,
                    "description": g.get("syrs_description", ""),
                    "parameters": params_str,
                    "asil": asil,
                    "verification": "HILS Test",
                    "source_doc": source_ref,
                    "review_status": review_status,
                }
            )

            srs_list.append(
                {
                    "req_id": srs_id,
                    "parent_syrs_id": syrs_id,
                    "parent_crs_id": crs_id,
                    "domain": dom,
                    "title": title_ko,
                    "description": g.get("srs_description", ""),
                    "parameters": params_str,
                    "asil": asil,
                    "verification": verif,
                    "source_doc": source_ref,
                    "review_status": review_status,
                }
            )

            syrts_raw = g.get("syrts_case") or {}
            syrts_list.append(
                {
                    "test_id": syrts_id,
                    "target_req_id": syrs_id,
                    "parent_crs_id": crs_id,
                    "domain": dom,
                    "title": title_ko,
                    "test_type": syrts_raw.get("test_type", "HILS 검증"),
                    "precondition": syrts_raw.get("precondition", ""),
                    "input_condition": syrts_raw.get("input_condition", ""),
                    "expected_result": syrts_raw.get("expected_result", ""),
                    "review_status": review_status,
                }
            )

            srts_ids_for_crs: List[str] = []
            srts_raw_list = g.get("srts_cases") or []
            if not srts_raw_list:
                srts_raw_list = [{"test_type": "정상/경계값", "precondition": "-", "input_condition": params_str, "expected_result": "요구사항 충족"}]

            for tc_idx, tc in enumerate(srts_raw_list, start=1):
                srts_id = f"SRTS-{dcode}-{seq:03d}-{tc_idx:02d}"
                srts_ids_for_crs.append(srts_id)
                srts_list.append(
                    {
                        "test_id": srts_id,
                        "target_req_id": srs_id,
                        "parent_crs_id": crs_id,
                        "domain": dom,
                        "title": title_ko,
                        "test_type": tc.get("test_type", "SW 단위 시험"),
                        "precondition": tc.get("precondition", ""),
                        "input_condition": tc.get("input_condition", ""),
                        "expected_result": tc.get("expected_result", ""),
                        "review_status": review_status,
                    }
                )

            rtm_list.append(
                {
                    "crs_id": crs_id,
                    "crs_source_doc": source_ref,
                    "domain": dom,
                    "title_ko": title_ko,
                    "syrs_id": syrs_id,
                    "srs_id": srs_id,
                    "syrts_id": syrts_id,
                    "srts_ids": ", ".join(srts_ids_for_crs),
                    "asil": asil,
                    "review_status": review_status,
                }
            )

    return {
        "summary": {
            "target_crs_count": len(work_cards),
            "syrs_count": len(syrs_list),
            "srs_count": len(srs_list),
            "syrts_count": len(syrts_list),
            "srts_count": len(srts_list),
            "hold_qa_count": sum(1 for r in rtm_list if "보류" in r["review_status"]),
        },
        "syrs": syrs_list,
        "srs": srs_list,
        "syrts": syrts_list,
        "srts": srts_list,
        "rtm": rtm_list,
    }
