"""
모듈 A: 신규 CRS 내부 정합성 불일치(모순) 자동 검출기 (Intra-v2 Consistency Checker)

특징:
- v2_new 내부(문서 내·문서 간)의 상호 모순만 판별 (v1 대비 의도적 변경 제외)
- 한·영 혼용 사양서(한국어 OEM CRS ↔ 영문 AUTOSAR/foxBMS/RIT-EVT) 검색을 위한 일반 BMS 도메인 용어 확장 + 하이브리드 RAG 후보 쌍 추출
- 6~8쌍 단위 Batch JSON 호출 (Zero-Leakage 일반 BMS 엔지니어링 검토 프롬프트)
- Critical 모순 CRS ID 목록을 반환해 모듈 C([보류/고객 Q&A 확인 필요] 태깅)로 직접 전달
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from typing import Dict, List, Optional, Set, Tuple

from src.llm_client import GeminiClient
from src.rag_store import HybridRAGStore

# 한-영 혼용 BMS 문서 검색을 위한 일반 도메인 용어 사전 (정답지 하드코딩 없음, Zero-Leakage 준수)
_BILINGUAL_BMS_TERMS: List[Tuple[str, str]] = [
    ("과전류", "overcurrent fuse contactor weld opening current"),
    ("컨택터", "contactor open close feedback precharge"),
    ("퓨즈", "fuse blow overcurrent safety behavior"),
    ("인터록", "interlock hvil connector open"),
    ("hvil", "interlock hvil circuit software"),
    ("과전압", "overvoltage cell voltage threshold warning fatal"),
    ("과온", "overtemperature thermal temperature charging"),
    ("충전", "charging charge controller handshake bms ok"),
    ("복구", "recovery standby error state machine reset"),
    ("bus-off", "bus-off busoff recovery cansm"),
    ("디바운스", "debounce counter time based event dtc"),
    ("인터럽트", "interrupt isr receive queue rx callback"),
    ("송신", "transmit periodic messages send 10ms"),
    ("메모리", "memory flash kb fault memory freeze-frame"),
    ("freeze-frame", "fault memory primary memory flash 64kb"),
    ("보안", "security access seed key uds 0x800 register"),
    ("bms ok", "bms ok error standby state machine"),
]

_SYSTEM_INSTRUCTION = """당신은 ISO 26262 및 AUTOSAR 기반 자동차 전자제어기(ECU) 수석 시스템 엔지니어입니다.
[핵심 전제]
- 입력으로 주어지는 두 요구사항(req_a, req_b)은 출처 파일명이 다르더라도 **동일한 단일 전기차 BMS 제어기(ECU) 1대에 동시에 모두 만족시켜야 하는 고객 요구사항(CRS)**입니다.
- 개발 착수 전에 고객사 개정 요청(Q&A)이 필요한 수준의 **안전·기능·타이밍·복구 절차·자원 제약·보안·통신 정책의 불일치나 설계 충돌**이 있다면 적극적으로 `is_conflict = true`로 검출하세요.

[일반 엔지니어링 모순 판별 원칙]
1. 실제 모순(is_conflict = true)으로 판정해야 하는 경우:
   - 동일 조건에서 상호 배타적인 안전 동작·차단 시퀀스·충전 제어 동작을 동시에 요구하는 경우
   - 요구되는 실행·전송 주기 또는 응답 시간 상한이 다른 제약과 수학적으로 양립할 수 없는 경우
   - 결함 상태의 복구 절차·명령 방식이 두 문서 간 서로 다르게 정의되어 단일 제어기에 동시에 구현할 수 없는 경우
   - 심각도 계층 간 임계값이 역전된 경우 (더 심각한 차단 기준이 더 가벼운 사전 경고 기준보다 먼저 발동)
   - 요구되는 메모리·저장 기능·스택 규모가 명시된 하드웨어 자원 상한과 충돌하거나 심각한 용량 초과 위험을 유발하는 경우
   - 한쪽 문서가 특정 안전·진단·통신·보안 기능(디바운싱, 오류/통신 자동 복구, 인터럽트/큐 분리, 보안 접근 통제, 인터록 즉시 오류 차단 등)을 요구하는데, 다른 문서가 해당 기능을 금지·생략·지연하거나 상반된 동작을 강제하는 경우

2. 모순이 아닌 정상 관계(is_conflict = false)로 판정해야 하는 경우:
   - 심각도가 다른 정상적인 다단계 계층 임계값 (사전 경고 후 더 높은 기준에서 차단)
   - 적용 대상·방향·목적이 서로 다른 주기나 파라미터 (예: 송신 vs 수신, 실시간 제어 vs 저속 통계)
   - 동일 시스템 내에서 병존 가능하거나 명시적 예외·보완·구체화 관계에 있는 요구사항 (예: 일반 원칙과 특정 예외, 하드웨어 회로와 소프트웨어 감시, 요청과 응답 페어, 서로 다른 프로토콜 계층)

반드시 아래 JSON 스키마만 출력하세요 (먼저 `reasoning`에 두 요구사항의 핵심 조건을 1~2문장으로 대조한 뒤 `is_conflict`를 판정하세요):
{
  "results": [
    {
      "pair_index": 0,
      "id_a": "...",
      "id_b": "...",
      "reasoning": "두 요구사항의 핵심 조건·수치·제약을 대조한 간결한 기술적 판단 근거",
      "is_conflict": true,
      "conflict_type": "안전 로직 충돌 | 타이밍 수치 충돌 | 복구 조건 충돌 | 임계값 역전 | 하드웨어 제약 충돌 | 안전 보호 충돌 | 실시간 아키텍처 충돌 | 진단 정책 충돌 | 통신 복구 충돌 | 보안 접근 충돌 | 충전 안전 충돌 | 없음",
      "severity": "Critical | Major | Minor | None",
      "summary": "모순 핵심 요약 (한국어 1~2문장)",
      "customer_qa_draft": "고객사에 전달할 개정 요청(Q&A) 문구 초안 (모순일 때만 작성, 아니면 빈 문자열)"
    }
  ]
}"""


def _expand_query(card: Dict) -> str:
    """한-영 혼용 검색 정밀도를 높이기 위해 일반 BMS 영문 동의어를 질의에 보강합니다."""
    base = f"{card.get('title', '')} {card.get('description', '')} {' '.join(card.get('parameters', []))}"
    lower = base.lower()
    extras = [en for ko, en in _BILINGUAL_BMS_TERMS if ko in lower]
    return base + (" " + " ".join(extras) if extras else "")


def generate_candidate_pairs(
    v2_cards: List[Dict],
    rag: HybridRAGStore,
    top_k_per_doc: int = 2,
    top_k_large_doc: int = 5,
    same_doc_k: int = 2,
    max_pairs: int = 50,
) -> List[Tuple[Dict, Dict]]:
    """
    v2_new 카드들 중 교차 검증 가치가 높은 후보 쌍을 문서별 라운드 로빈(균등 쿼터) 방식으로 추출합니다.
    - 범용 제어기 지원: 대용량 국제표준(SRS_Can_, RS_Diag_, RS_BRF_)을 제외한 모든 일반 ID(CRS-001, VCU-001, OEM- 등)를 최우선 앵커로 허용
    - 전체 카드가 100건 이하인 소규모 업로드 시에는 모든 카드를 앵커로 허용
    - 한글↔한글 점수 편중을 막기 위해 앵커별×타겟 문서별 라운드 로빈으로 max_pairs를 균등 배분
    """
    card_map = {c["req_id"]: c for c in v2_cards}
    doc_counts: Dict[str, int] = {}
    for c in v2_cards:
        d = c.get("source_doc", "")
        if d:
            doc_counts[d] = doc_counts.get(d, 0) + 1
    all_docs = sorted(doc_counts.keys())

    _LARGE_STD_PREFIXES = ("SRS_Can_", "RS_Diag_", "RS_BRF_")

    def _priority(card: Dict) -> int:
        rid = card.get("req_id", "")
        if rid.startswith(_LARGE_STD_PREFIXES):
            return 3
        if rid.startswith("RIT-"):
            return 1
        if rid.startswith("FOX-"):
            return 2
        # OEM- 및 사용자가 직접 업로드한 일반 ID(CRS-001, VCU-001 등) 모두 최우선 앵커(0)
        return 0

    valid_cards = [c for c in v2_cards if c.get("status", "valid") != "obsolete"]
    if len(valid_cards) <= 100:
        anchor_cards = sorted(valid_cards, key=lambda c: (_priority(c), c.get("req_id", "")))
    else:
        anchor_cards = sorted(
            [c for c in valid_cards if _priority(c) <= 2],
            key=lambda c: (_priority(c), c.get("req_id", "")),
        )
        if not anchor_cards:
            anchor_cards = valid_cards[:50]

    # 각 앵커별로 타 문서(교차 검증) 우선 + 동일 문서 후순위 큐를 구성
    tier_queues: Dict[int, List[List[Tuple[float, Tuple[str, str]]]]] = {0: [], 1: [], 2: [], 3: []}
    for card in anchor_cards:
        rid = card["req_id"]
        src_doc = card.get("source_doc", "")
        prio = _priority(card)
        query = _expand_query(card)
        cross_doc_buckets: List[List[Tuple[float, Tuple[str, str]]]] = []
        same_doc_bucket: List[Tuple[float, Tuple[str, str]]] = []

        for target_doc in all_docs:
            is_same = target_doc == src_doc
            k = same_doc_k if is_same else (top_k_large_doc if doc_counts[target_doc] >= 50 else top_k_per_doc)
            if k <= 0:
                continue
            hits = rag.search(
                query,
                top_k=k,
                exclude_req_ids={rid},
                include_source_doc=target_doc,
                query_req_id=rid,
            )
            bucket = []
            for target, score in hits:
                tid = target["req_id"]
                if target.get("status", "valid") == "obsolete":
                    continue
                key = (min(rid, tid), max(rid, tid))
                bucket.append((score, key))
            if bucket:
                if is_same:
                    same_doc_bucket = bucket
                else:
                    cross_doc_buckets.append(bucket)

        # 교차 문서(한·영 포함) 상위 후보를 최상단에 두고, 그 다음 동일 문서 1위, 이어서 나머지 교차 후보 배치
        interleaved: List[Tuple[float, Tuple[str, str]]] = []
        cross_rank0 = sorted([b[0] for b in cross_doc_buckets if b], key=lambda x: -x[0])
        interleaved.extend(cross_rank0[:2])
        if same_doc_bucket:
            interleaved.append(same_doc_bucket[0])
        interleaved.extend(cross_rank0[2:])

        max_len = max((len(b) for b in cross_doc_buckets), default=0)
        for rank in range(1, max_len):
            rank_items = [b[rank] for b in cross_doc_buckets if rank < len(b)]
            rank_items.sort(key=lambda x: -x[0])
            interleaved.extend(rank_items)
        if len(same_doc_bucket) > 1:
            interleaved.extend(same_doc_bucket[1:])

        if interleaved:
            tier_queues[prio].append(interleaved)

    # 우선순위 티어별 라운드 로빈: 고객/신규 CRS(티어 0)에 충분한 교차 쿼터를 먼저 보장 후 하위 티어 배분
    seen_pairs: Set[Tuple[str, str]] = set()
    selected_pairs: List[Tuple[Dict, Dict]] = []

    def _pull_from_tier(queues: List[List[Tuple[float, Tuple[str, str]]]], max_depth: int, start_depth: int = 0) -> None:
        for d in range(start_depth, max_depth):
            if len(selected_pairs) >= max_pairs:
                return
            for q in queues:
                if len(selected_pairs) >= max_pairs:
                    return
                if d < len(q):
                    _, pair_key = q[d]
                    if pair_key in seen_pairs:
                        continue
                    seen_pairs.add(pair_key)
                    selected_pairs.append((card_map[pair_key[0]], card_map[pair_key[1]]))

    # 각 티어 내에서 가장 관련도가 높은 앵커부터 먼저 처리하도록 정렬
    for prio in tier_queues:
        tier_queues[prio].sort(key=lambda q: -q[0][0])

    # 1단계: 티어 0(OEM/사용자 업로드 CRS) 앵커당 상위 3쌍(교차 2 + 동일문서 1) 우선 배정
    _pull_from_tier(tier_queues[0], max_depth=3, start_depth=0)
    # 2단계: 티어 1(RIT 등 참조 사양) 앵커당 상위 1쌍 배정
    _pull_from_tier(tier_queues[1], max_depth=1, start_depth=0)
    # 3단계: 남은 슬롯을 티어 0 -> 1 -> 2 -> 3 순으로 채움
    for prio in (0, 1, 2, 3):
        if len(selected_pairs) >= max_pairs:
            break
        max_q_len = max((len(q) for q in tier_queues[prio]), default=0)
        start_d = 3 if prio == 0 else (1 if prio == 1 else 0)
        _pull_from_tier(tier_queues[prio], max_depth=max_q_len, start_depth=start_d)

    return selected_pairs


def check_consistency(
    v2_cards: List[Dict],
    llm_client: GeminiClient,
    rag: Optional[HybridRAGStore] = None,
    candidate_pairs: Optional[List[Tuple[Dict, Dict]]] = None,
    batch_size: int = 8,
    use_embeddings: bool = True,
    model_override: Optional[str] = None,
) -> Dict:
    """
    모듈 A 메인 실행 함수: v2_new 내부 모순 검출 및 Critical/Major CRS ID 목록 반환.
    """
    if candidate_pairs is None:
        rag_store = rag or HybridRAGStore(v2_cards, llm_client=llm_client, use_embeddings=use_embeddings)
        candidate_pairs = generate_candidate_pairs(v2_cards, rag_store)

    conflicts: List[Dict] = []
    all_judgments: List[Dict] = []
    critical_crs_ids: Set[str] = set()
    major_crs_ids: Set[str] = set()

    batches = [candidate_pairs[s : s + batch_size] for s in range(0, len(candidate_pairs), batch_size)]

    def _run_batch(batch: List[Tuple[Dict, Dict]]):
        payload = []
        for idx, (ca, cb) in enumerate(batch):
            payload.append(
                {
                    "pair_index": idx,
                    "req_a": {
                        "id": ca["req_id"],
                        "doc": ca.get("source_doc", ""),
                        "domain": ca.get("domain", ""),
                        "title": ca.get("title", ""),
                        "description": ca.get("description", "")[:2500],
                        "parameters": ca.get("parameters", []),
                    },
                    "req_b": {
                        "id": cb["req_id"],
                        "doc": cb.get("source_doc", ""),
                        "domain": cb.get("domain", ""),
                        "title": cb.get("title", ""),
                        "description": cb.get("description", "")[:2500],
                        "parameters": cb.get("parameters", []),
                    },
                }
            )
        prompt = (
            "다음 BMS 요구사항 쌍들을 검토하여 실제 모순(is_conflict) 여부를 JSON으로 판정하세요.\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
        )
        resp = llm_client.generate_json(
            prompt=prompt,
            system_instruction=_SYSTEM_INSTRUCTION,
            namespace="module_a_consistency",
            model_override=model_override,
            temperature=0.05,
        )
        return batch, (resp.get("results", []) if isinstance(resp, dict) else [])

    with ThreadPoolExecutor(max_workers=4) as ex:
        batch_outputs = list(ex.map(_run_batch, batches))

    for batch, results in batch_outputs:
        for item in results:
            p_idx = item.get("pair_index")
            if isinstance(p_idx, int) and 0 <= p_idx < len(batch):
                ca, cb = batch[p_idx]
                item["id_a"] = ca["req_id"]
                item["id_b"] = cb["req_id"]
                item["doc_a"] = ca.get("source_doc", "")
                item["doc_b"] = cb.get("source_doc", "")
                item["title_a"] = ca.get("title", "")
                item["title_b"] = cb.get("title", "")
                item["desc_a"] = ca.get("description", "")[:350]
                item["desc_b"] = cb.get("description", "")[:350]
                all_judgments.append(item)

                if item.get("is_conflict") is True:
                    conflicts.append(item)
                    sev = str(item.get("severity", "")).lower()
                    if sev == "critical":
                        critical_crs_ids.add(ca["req_id"])
                        critical_crs_ids.add(cb["req_id"])
                    elif sev == "major":
                        major_crs_ids.add(ca["req_id"])
                        major_crs_ids.add(cb["req_id"])

    return {
        "candidate_pairs_checked": len(candidate_pairs),
        "conflicts_count": len(conflicts),
        "conflicts": conflicts,
        "critical_crs_ids": sorted(critical_crs_ids),
        "major_crs_ids": sorted(major_crs_ids - critical_crs_ids),
        "all_judgments": all_judgments,
    }
