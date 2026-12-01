"""
Step 4: 정량 KPI 자동 채점 및 전체 사양서 생성 평가 스크립트 (eval/run_eval.py)

측정 KPI:
1. 정합성 불일치 검출 (모듈 A): Recall ≥ 85%, Precision ≥ 80% (충돌 13건 + Hard Negative 12건, 무방향 집합 매칭)
   + End-to-End Hybrid RAG 후보군 검색 커버리지 병행 보고
2. 변경분(Diff) 4클래스 분류 (모듈 B): 정확도 ≥ 90% (v1 276건 ↔ v2 355건 전수 대조) + 기존 SRS 영향도 일치율
3. 전체 생성(ADDED + MODIFIED 88건, 모듈 C) + 엄밀 검증(validator.py):
   - ID 참조 무결성: Invalid ID Rate = 0%
   - 양방향 추적성 커버리지: 100%
   - 핵심 수치 보존율 (Parameter Fidelity, 본문·시험조건만 검사): ≥ 95%
4. 전체 생성 결과 Word 4종 + Excel 1종 내보내기 및 eval/eval_report.md 자동 작성
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Dict, List, Set, Tuple

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.consistency_checker import check_consistency, generate_candidate_pairs
from src.diff_analyzer import analyze_diff
from src.exporter import export_four_word_specs, export_unified_excel
from src.llm_client import GeminiClient
from src.rag_store import HybridRAGStore
from src.spec_generator import generate_specs_and_rtm
from src.validator import validate_pipeline_outputs


def evaluate_module_a(
    v2_cards: List[Dict],
    gt: Dict,
    client: GeminiClient,
    v2_rag: HybridRAGStore,
) -> Tuple[Dict, Dict]:
    """모듈 A 정량 평가 (25쌍 벤치마크 혼동 행렬 + RAG 후보 검색 커버리지)."""
    v2_map = {c["req_id"]: c for c in v2_cards}

    # 1. End-to-End Hybrid RAG 후보 검색 커버리지 실측
    rag_pairs = generate_candidate_pairs(v2_cards, v2_rag)
    rag_pair_sets = {frozenset([a["req_id"], b["req_id"]]) for a, b in rag_pairs}

    rag_conf_hits = 0
    for c in gt["conflicts"]:
        acc = c.get("acceptable_pairs", [c["pair"]])
        if any(frozenset(p) in rag_pair_sets for p in acc):
            rag_conf_hits += 1
    rag_hn_hits = sum(1 for h in gt["non_conflicts_hard_negative"] if frozenset(h["pair"]) in rag_pair_sets)

    # 2. 정밀 채점용 25쌍 벤치마크 (Positive 13건 + Hard Negative 12건) 실행
    bench_pairs = []
    for c in gt["conflicts"]:
        id_a, id_b = c["pair"]
        bench_pairs.append((v2_map[id_a], v2_map[id_b]))
    for h in gt["non_conflicts_hard_negative"]:
        id_a, id_b = h["pair"]
        bench_pairs.append((v2_map[id_a], v2_map[id_b]))

    # 2-Tier 하이브리드 전략: 정밀 교차 추론이 필요한 모듈 A는 gemini-4-neon + batch_size=4 적용
    res_a = check_consistency(
        v2_cards,
        client,
        candidate_pairs=bench_pairs,
        batch_size=4,
        model_override="gemini-4-neon",
    )

    # 무방향 집합({ID_A, ID_B}) 매칭 채점
    pred_conflict_sets: Set[frozenset] = {
        frozenset([c["id_a"], c["id_b"]]) for c in res_a["conflicts"]
    }

    tp_list, fn_list, fp_list, tn_list = [], [], [], []
    for c in gt["conflicts"]:
        acc_sets = [frozenset(p) for p in c.get("acceptable_pairs", [c["pair"]])]
        if any(s in pred_conflict_sets for s in acc_sets):
            tp_list.append(c["id"])
        else:
            fn_list.append({"id": c["id"], "pair": c["pair"], "summary": c["summary"]})

    for h in gt["non_conflicts_hard_negative"]:
        s = frozenset(h["pair"])
        if s in pred_conflict_sets:
            fp_list.append({"id": h["id"], "pair": h["pair"], "reason": h["reason"]})
        else:
            tn_list.append(h["id"])

    tp, fn, fp, tn = len(tp_list), len(fn_list), len(fp_list), len(tn_list)
    recall = round(tp / max(tp + fn, 1) * 100, 2)
    precision = round(tp / max(tp + fp, 1) * 100, 2)
    f1 = round(2 * precision * recall / max(precision + recall, 1e-9), 2)

    metrics_a = {
        "benchmark_total_pairs": len(bench_pairs),
        "confusion_matrix": {"TP": tp, "FN": fn, "FP": fp, "TN": tn},
        "recall_pct": recall,
        "precision_pct": precision,
        "f1_pct": f1,
        "recall_passed": recall >= 85.0,
        "precision_passed": precision >= 80.0,
        "missed_conflicts_fn": fn_list,
        "false_positives_fp": fp_list,
        "rag_retrieval_coverage": {
            "total_rag_pairs": len(rag_pairs),
            "conflict_recall_pct": round(rag_conf_hits / len(gt["conflicts"]) * 100, 2),
            "conflict_hits": f"{rag_conf_hits}/{len(gt['conflicts'])}",
            "hard_negative_hits": f"{rag_hn_hits}/{len(gt['non_conflicts_hard_negative'])}",
        },
    }
    return metrics_a, res_a


def evaluate_module_b(
    v1_cards: List[Dict],
    v2_cards: List[Dict],
    srs_cards: List[Dict],
    gt: Dict,
    client: GeminiClient,
) -> Tuple[Dict, Dict]:
    """모듈 B 정량 평가 (4클래스 Diff 전수 정확도 + LLM 판별 구간 정확도 + SRS 영향도)."""
    res_b = analyze_diff(v1_cards, v2_cards, srs_cards, llm_client=client, batch_size=8)
    pred_map = {d["req_id"]: d["status"] for d in res_b["diff_items"]}
    gt_diff = gt["diff_labels"]

    correct_all = 0
    errors = []
    llm_total, llm_correct = 0, 0

    for rid, info in gt_diff.items():
        gt_st = info["status"]
        pr_st = pred_map.get(rid, "MISSING")
        if pr_st == gt_st:
            correct_all += 1
        else:
            errors.append({"req_id": rid, "gt": gt_st, "pred": pr_st, "subtype": info.get("subtype")})

        if info.get("subtype") in ("wording_or_format_only", "semantic_change"):
            llm_total += 1
            if pr_st == gt_st:
                llm_correct += 1

    acc_all = round(correct_all / max(len(gt_diff), 1) * 100, 2)
    acc_llm_subset = round(llm_correct / max(llm_total, 1) * 100, 2)

    # SRS 영향도 일치 확인
    gt_imp_map = {x["crs_id"]: set(x["impacted_srs_ids"]) for x in gt.get("srs_impact_expected", [])}
    pr_imp_map = {x["crs_id"]: set(x["impacted_srs_ids"]) for x in res_b.get("srs_impacts", [])}
    imp_match = sum(1 for k, v in gt_imp_map.items() if pr_imp_map.get(k) == v)

    metrics_b = {
        "total_evaluated": len(gt_diff),
        "correct_count": correct_all,
        "accuracy_pct": acc_all,
        "passed": acc_all >= 90.0,
        "llm_hard_subset_accuracy_pct": acc_llm_subset,
        "llm_hard_subset_detail": f"{llm_correct}/{llm_total}",
        "dedup_ratio_pct": res_b["summary"]["dedup_ratio_pct"],
        "hash_exact_skipped": res_b["summary"]["hash_exact_skipped"],
        "srs_impact_match": f"{imp_match}/{len(gt_imp_map)}",
        "errors": errors[:15],
    }
    return metrics_b, res_b


def write_eval_report(metrics: Dict, out_path: Path) -> None:
    """발표/보고서 바로 활용 가능한 eval/eval_report.md 마크다운 리포트를 작성합니다."""
    ma = metrics["module_a"]
    mb = metrics["module_b"]
    mc = metrics["module_c_validation"]
    cm = ma["confusion_matrix"]

    lines = [
        "# BMS CRS AI 자동 검토·작성 PoC 정량 KPI 평가 리포트",
        "",
        f"> **평가 일자**: {metrics['evaluated_at']}  ",
        f"> **사용 모델**: `{metrics['model']}` (Batch JSON + `data/cache/` 로컬 캐싱)  ",
        f"> **평가 데이터**: `v1_baseline` ({metrics['dataset']['v1_total']}건) ↔ `v2_new` ({metrics['dataset']['v2_total']}건) / `BMS_SRS_v1.0.docx` v1.2 ({metrics['dataset']['baseline_srs_total']}건)",
        "",
        "---",
        "",
        "## 1. 핵심 KPI 달성 현황 요약",
        "",
        "| 평가 항목 | 측정 지표 | 목표 기준 | 실측 결과 | 달성 여부 |",
        "| :--- | :--- | :---: | :---: | :---: |",
        f"| **모듈 A (정합성 모순 검출)** | 재현율 (Recall) | **≥ 85.0%** | **{ma['recall_pct']}%** (`TP={cm['TP']}, FN={cm['FN']}`) | {'✅ 달성' if ma['recall_passed'] else '⚠️ 보완 필요'} |",
        f"| **모듈 A (정합성 모순 검출)** | 정밀도 (Precision) | **≥ 80.0%** | **{ma['precision_pct']}%** (`TP={cm['TP']}, FP={cm['FP']}`) | {'✅ 달성' if ma['precision_passed'] else '⚠️ 보완 필요'} |",
        f"| **모듈 B (변경분 Diff 분류)** | 4클래스 전수 정확도 | **≥ 90.0%** | **{mb['accuracy_pct']}%** (`{mb['correct_count']}/{mb['total_evaluated']}`) | {'✅ 달성' if mb['passed'] else '⚠️ 보완 필요'} |",
        f"| **모듈 C (ID 참조 무결성)** | 유효하지 않은 ID 비율 | **0.0%** | **{mc['id_integrity']['invalid_id_rate_pct']}%** (`{mc['id_integrity']['invalid_count']}/{mc['id_integrity']['total_references']}`) | {'✅ 달성' if mc['id_integrity']['passed'] else '⚠️ 보완 필요'} |",
        f"| **모듈 C (핵심 수치 보존율)** | Parameter Fidelity *(본문·시험조건만 엄밀 검증)* | **≥ 95.0%** | **{mc['parameter_fidelity']['fidelity_pct']}%** (`{mc['parameter_fidelity']['preserved_parameters']}/{mc['parameter_fidelity']['total_checked_parameters']}`) | {'✅ 달성' if mc['parameter_fidelity']['passed'] else '⚠️ 보완 필요'} |",
        f"| **모듈 C (양방향 추적성)** | CRS → SyRS → SRS → SyRTS/SRTS 연결률 | **100.0%** | **{mc['traceability_coverage']['coverage_pct']}%** (`{mc['traceability_coverage']['mapped_crs_count']}/{mc['traceability_coverage']['target_crs_count']}`) | {'✅ 달성' if mc['traceability_coverage']['passed'] else '⚠️ 보완 필요'} |",
        "",
        "---",
        "",
        "## 2. 모듈별 상세 분석",
        "",
        "### 2.1 모듈 A — 정합성 불일치 검출 (Zero-Leakage 프롬프트)",
        f"- **혼동 행렬 (25쌍 벤치마크: 충돌 13건 + Hard Negative 12건)**: `TP={cm['TP']}`, `FN={cm['FN']}`, `FP={cm['FP']}`, `TN={cm['TN']}` (**F1 = {ma['f1_pct']}%**)",
        f"- **End-to-End Hybrid RAG 후보 검색 커버리지**: 총 {ma['rag_retrieval_coverage']['total_rag_pairs']}쌍 중 정답 충돌 **{ma['rag_retrieval_coverage']['conflict_hits']} ({ma['rag_retrieval_coverage']['conflict_recall_pct']}%)**, Hard Negative **{ma['rag_retrieval_coverage']['hard_negative_hits']}** 포함",
        f"- **미탐(FN) 항목**: `{[x['id'] for x in ma['missed_conflicts_fn']] or '없음'}`",
        f"- **오탐(FP) 항목**: `{[x['id'] for x in ma['false_positives_fp']] or '없음'}`",
        "",
        "### 2.2 모듈 B — 변경분(Diff) 분류 및 기존 SRS 영향도",
        f"- **1단계 해시 스킵 효율**: 전체 `v2` 355건 중 **{mb['hash_exact_skipped']}건** LLM 호출 스킵 (전체 중복 제거율 **{mb['dedup_ratio_pct']}%**)",
        f"- **2단계 LLM 난이도 구간(표현 변경 27건 + 실질 변경 6건) 정확도**: **{mb['llm_hard_subset_accuracy_pct']}%** (`{mb['llm_hard_subset_detail']}`)",
        f"- **기존 `BMS_SRS_v1.0.docx` 영향도 매핑 일치**: **{mb['srs_impact_match']}**",
        "",
        "### 2.3 모듈 C — 전체 생성(88건) 및 4종 사양서·RTM 산출물",
        f"- **전체 생성 규모**: 대상 CRS **{metrics['module_c_summary']['target_crs_count']}건** → `SyRS` **{metrics['module_c_summary']['syrs_count']}건**, `SRS` **{metrics['module_c_summary']['srs_count']}건**, `SyRTS` **{metrics['module_c_summary']['syrts_count']}건**, `SRTS` **{metrics['module_c_summary']['srts_count']}건**",
        f"- **M1 → M3 안전 연계**: Critical 모순 보류(`[보류 / 고객 Q&A 확인 필요]`) **{metrics['module_c_summary']['hold_qa_count']}건** 자동 태깅",
        f"- **누락 수치 상세 (`missing_details`)**: {len(mc['parameter_fidelity']['missing_details'])}건",
        "",
        "---",
        "",
        "## 3. 실행 성능 및 API 비용 효율",
        f"- **총 소요 시간**: {metrics['elapsed_sec']}초",
        f"- **Gemini API 통계**: 신규 호출 `{metrics['api_stats']['api_calls']}회`, 로컬 캐시 히트 `{metrics['api_stats']['cache_hits']}회`, 입력 `{metrics['api_stats']['prompt_tokens']:,}` 토큰, 출력 `{metrics['api_stats']['output_tokens']:,}` 토큰",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    t0 = time.time()
    v1_cards = json.load(open(BASE / "data" / "parsed" / "v1_baseline_cards.json", encoding="utf-8"))
    v2_cards = json.load(open(BASE / "data" / "parsed" / "v2_new_cards.json", encoding="utf-8"))
    srs_cards = json.load(open(BASE / "data" / "parsed" / "baseline_srs_cards.json", encoding="utf-8"))
    gt = json.load(open(BASE / "eval" / "ground_truth.json", encoding="utf-8"))

    client = GeminiClient()
    print(f"[Step 4] Model={client.model} | v1={len(v1_cards)}, v2={len(v2_cards)}, srs={len(srs_cards)}", flush=True)

    v2_rag = HybridRAGStore(v2_cards, llm_client=client, use_embeddings=True)
    srs_rag = HybridRAGStore(srs_cards, llm_client=client, use_embeddings=False)

    # 1. Module A 평가
    print("[1/4] Evaluating Module A (Consistency Checker)...", flush=True)
    metrics_a, res_a = evaluate_module_a(v2_cards, gt, client, v2_rag)
    print(f"  -> Recall={metrics_a['recall_pct']}%, Precision={metrics_a['precision_pct']}%, CM={metrics_a['confusion_matrix']}", flush=True)

    # 2. Module B 평가
    print("[2/4] Evaluating Module B (Diff & SRS Impact)...", flush=True)
    metrics_b, res_b = evaluate_module_b(v1_cards, v2_cards, srs_cards, gt, client)
    print(f"  -> Accuracy={metrics_b['accuracy_pct']}%, LLM_Hard={metrics_b['llm_hard_subset_detail']}, SRS_Impact={metrics_b['srs_impact_match']}", flush=True)

    # 3. Module C 전체 생성 (ADDED + MODIFIED 전수)
    v2_map = {c["req_id"]: c for c in v2_cards}
    target_ids = [
        d["req_id"] for d in res_b["diff_items"]
        if d["status"] in ("ADDED", "MODIFIED") and d["req_id"] in v2_map
    ]
    # OEM -> FOX -> RIT -> AUTOSAR 순으로 정렬해 사양서 가독성 극대화
    def _order_key(rid: str) -> tuple:
        if rid.startswith("OEM-"): return (0, rid)
        if rid.startswith("FOX-"): return (1, rid)
        if rid.startswith("RIT-"): return (2, rid)
        return (3, rid)
    target_ids.sort(key=_order_key)
    target_cards = [v2_map[rid] for rid in target_ids]

    print(f"[3/4] Running Module C Full Generation on ALL {len(target_cards)} ADDED+MODIFIED CRS items...", flush=True)
    res_c = generate_specs_and_rtm(
        target_crs_cards=target_cards,
        llm_client=client,
        critical_crs_ids=set(res_a["critical_crs_ids"]),
        major_crs_ids=set(res_a.get("major_crs_ids", [])),
        baseline_srs_rag=srs_rag,
        batch_size=5,
        max_items=None,
    )

    val = validate_pipeline_outputs(v2_cards, target_ids, res_c, res_a)
    print(
        f"  -> ID_Invalid={val['id_integrity']['invalid_id_rate_pct']}%, "
        f"Coverage={val['traceability_coverage']['coverage_pct']}%, "
        f"ParamFidelity={val['parameter_fidelity']['fidelity_pct']}% "
        f"({val['parameter_fidelity']['preserved_parameters']}/{val['parameter_fidelity']['total_checked_parameters']})",
        flush=True,
    )

    # 4. 전체 산출물 Word 4종 + Excel 1종 내보내기 및 리포트 저장
    print("[4/4] Exporting full 4 Word specs + unified RTM Excel & eval_report.md...", flush=True)
    word_paths = export_four_word_specs(res_c, BASE / "output")
    excel_path = export_unified_excel(res_c, res_a, res_b, BASE / "output")

    elapsed = round(time.time() - t0, 1)
    metrics = {
        "evaluated_at": date.today().isoformat(),
        "model": client.model,
        "elapsed_sec": elapsed,
        "dataset": {
            "v1_total": len(v1_cards),
            "v2_total": len(v2_cards),
            "baseline_srs_total": len(srs_cards),
        },
        "module_a": metrics_a,
        "module_b": metrics_b,
        "module_c_summary": res_c["summary"],
        "module_c_validation": val,
        "exported_files": {"word": word_paths, "excel": excel_path},
        "api_stats": client.stats,
    }

    (BASE / "eval" / "eval_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_eval_report(metrics, BASE / "eval" / "eval_report.md")
    print(f"[DONE] Saved eval/eval_report.md & eval/eval_metrics.json in {elapsed}s", flush=True)


if __name__ == "__main__":
    main()
