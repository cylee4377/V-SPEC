"""
2-2단계: 미사용 고객 문서(Unseen Hold-out: EV OBC) Frozen 엔진 End-to-End 재측정 스크립트

원칙:
1. 백엔드 src/*.py는 단 한 줄도 수정하지 않은 상태(100% Frozen)로 실행.
2. 메인 지표는 정답 쌍을 알려주지 않고 RAG 후보 자동 추출(max_pairs=50, use_embeddings=True) ->
   모듈 A(gemini-4-neon) 판정까지 전체 파이프라인을 돌린 End-to-End Recall/Precision.
3. 비교 분석용으로 RAG 후보 검색 포함률 + 20쌍(Positive 10 + Hard Negative 10) 판별기 단독 정확도 병행 측정.
4. 모듈 B(Diff 4클래스 전수 정확도) 및 모듈 C(4종 사양서 ID 오류율 · 핵심 수치 보존율 · 양방향 추적성) 전수 측정.
5. 결과는 eval/holdout_eval_metrics.json 및 eval/holdout_eval_report.md에 투명하게 기록.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Dict, List, Set

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.consistency_checker import check_consistency, generate_candidate_pairs
from src.diff_analyzer import analyze_diff
from src.llm_client import GeminiClient
from src.parser import parse_directory
from src.rag_store import HybridRAGStore
from src.spec_generator import generate_specs_and_rtm
from src.validator import validate_pipeline_outputs

HOLDOUT_V1_DIR = BASE / "data" / "holdout_unseen" / "v1_baseline"
HOLDOUT_V2_DIR = BASE / "data" / "holdout_unseen" / "v2_new"
GT_PATH = BASE / "eval" / "holdout_ground_truth.json"
BMS_METRICS_PATH = BASE / "eval" / "eval_metrics.json"
OUT_METRICS = BASE / "eval" / "holdout_eval_metrics.json"
OUT_REPORT = BASE / "eval" / "holdout_eval_report.md"


def _estimate_cost_krw(stats: Dict) -> int:
    """실제 토큰 사용량 기반 보수적 원화 환산 추정치(2-Tier 혼합 기준)."""
    in_tok = stats.get("prompt_tokens", 0)
    out_tok = stats.get("output_tokens", 0)
    usd = (in_tok / 1_000_000) * 0.50 + (out_tok / 1_000_000) * 3.00
    return int(round(usd * 1400))


def write_holdout_report(metrics: Dict, bms_metrics: Dict, out_path: Path) -> None:
    """조정 문서(EV BMS) vs 미사용 문서(Unseen EV OBC) 투명 비교 리포트를 작성합니다."""
    e2e = metrics["module_a_e2e"]
    iso = metrics["module_a_isolated_20pairs"]
    mb = metrics["module_b"]
    mc = metrics["module_c_validation"]

    bms_a = bms_metrics.get("module_a", {})
    bms_b = bms_metrics.get("module_b", {})
    bms_c = bms_metrics.get("module_c_validation", {})

    lines = [
        "# V-SPEC 미사용 고객 문서(Unseen Hold-out: EV OBC) 일반화 재측정 리포트",
        "",
        f"> **평가 일자**: {metrics['evaluated_at']}  ",
        f"> **엔진 상태**: `src/*.py` 100% 동결 (Frozen — 프롬프트·임계치·규칙 무변경)  ",
        f"> **평가 도메인**: 전기차 11kW 온보드차저 (EV On-Board Charger, OBC) 한·영 혼용 CRS (`v1` {metrics['dataset']['v1_total']}건 ↔ `v2` {metrics['dataset']['v2_total']}건)  ",
        f"> **사용 모델**: 모듈 A `gemini-4-neon` (2-Tier) / 모듈 B·C `gemini-3.8-flash` / 임베딩 `gemini-embedding-001` (`use_cache=True`)",
        "",
        "---",
        "",
        "## 1. 조정 문서(EV BMS 355건) vs 미사용 신규 문서(Unseen EV OBC 29건) 핵심 비교",
        "",
        "| 평가 항목 | 측정 지표 | 조정 문서 (EV BMS 355건) | 미사용 문서 (Unseen OBC 29건) | 비고 |",
        "| :--- | :--- | :---: | :---: | :--- |",
        f"| **모듈 A (End-to-End 메인)** | RAG 자동 추출 → 모순 검출 재현율(Recall) | 84.6% *(RAG 후보 포함률)* | **{e2e['recall_pct']}%** (`TP={e2e['TP']}, FN={e2e['FN']}`) | 정답 쌍 미제공 · `max_pairs=50` |",
        f"| **모듈 A (End-to-End 메인)** | RAG 자동 추출 → 모순 검출 정밀도(Precision) | — *(25쌍 벤치마크 100%)* | **{e2e['precision_pct']}%** (`TP={e2e['TP']}, FP={e2e['FP']}`) | 전체 {e2e['total_rag_pairs']}쌍 중 오탐 포함 |",
        f"| **모듈 A (비교: 판별기 단독)** | 지정 쌍 벤치마크 재현율 / 정밀도 | {bms_a.get('recall_pct', 100.0)}% / {bms_a.get('precision_pct', 100.0)}% *(25쌍)* | **{iso['recall_pct']}% / {iso['precision_pct']}%** *(20쌍)* | Positive 10 + Hard Neg 10 |",
        f"| **모듈 A (비교: RAG 검색)** | 후보군 포함률 (Recall@50) | {bms_a.get('rag_retrieval_coverage', {}).get('conflict_recall_pct', 84.6)}% ({bms_a.get('rag_retrieval_coverage', {}).get('conflict_hits', '11/13')}) | **{e2e['rag_candidate_recall_pct']}%** (`{e2e['rag_candidate_hits']}`) | 한·영 교차 임베딩 RAG |",
        f"| **모듈 B (변경분 Diff)** | 4클래스 전수 분류 정확도 | {bms_b.get('accuracy_pct', 98.88)}% (`354/358`) | **{mb['accuracy_pct']}%** (`{mb['correct_count']}/{mb['total_evaluated']}`) | 중복 제거율 {mb['dedup_ratio_pct']}% |",
        f"| **모듈 C (ID 무결성)** | 유효하지 않은 ID 비율 | {bms_c.get('id_integrity', {}).get('invalid_id_rate_pct', 0.0)}% (`0/114`) | **{mc['id_integrity']['invalid_id_rate_pct']}%** (`{mc['id_integrity']['invalid_count']}/{mc['id_integrity']['total_references']}`) | 프로그램적 검증기 |",
        f"| **모듈 C (수치 보존율)** | 핵심 수치 보존율 *(본문·시험조건)* | {bms_c.get('parameter_fidelity', {}).get('fidelity_pct', 100.0)}% (`28/28`) | **{mc['parameter_fidelity']['fidelity_pct']}%** (`{mc['parameter_fidelity']['preserved_parameters']}/{mc['parameter_fidelity']['total_checked_parameters']}`) | 누락 {len(mc['parameter_fidelity']['missing_details'])}건 |",
        f"| **모듈 C (양방향 추적성)** | CRS → 4종 사양서 연결률 | {bms_c.get('traceability_coverage', {}).get('coverage_pct', 100.0)}% (`88/88`) | **{mc['traceability_coverage']['coverage_pct']}%** (`{mc['traceability_coverage']['mapped_crs_count']}/{mc['traceability_coverage']['target_crs_count']}`) | 변경·신규 {metrics['module_c_summary']['target_crs_count']}건 전수 |",
        "",
        "---",
        "",
        "## 2. 모듈 A 미탐(FN) · 오탐(FP) 투명 분석",
        "",
        "### 2.1 End-to-End 파이프라인 (RAG 후보 50쌍 자동 추출 → `gemini-4-neon` 판정)",
        f"- **정량 성적**: `TP={e2e['TP']}`, `FN={e2e['FN']}`, `FP={e2e['FP']}` → **Recall = {e2e['recall_pct']}%**, **Precision = {e2e['precision_pct']}%**, **F1 = {e2e['f1_pct']}%**",
        f"- **RAG 후보 누락 (검색 단계 미탐)**: `{[x['id'] for x in e2e['missed_in_rag']] or '없음'}`",
    ]
    for item in e2e["missed_in_rag"]:
        lines.append(f"  - `{item['id']}` (`{item['pair'][0]} ↔ {item['pair'][1]}`): {item['summary']}")

    lines.append(f"- **RAG 후보 포함 후 LLM 미탐 (판별 단계 FN)**: `{[x['id'] for x in e2e['missed_in_llm']] or '없음'}`")
    for item in e2e["missed_in_llm"]:
        lines.append(f"  - `{item['id']}` (`{item['pair'][0]} ↔ {item['pair'][1]}`): {item['summary']}")

    lines.append(f"- **End-to-End 오탐 (FP, 총 {len(e2e['false_positives'])}건)**:")
    if not e2e["false_positives"]:
        lines.append("  - 없음 (0건)")
    else:
        for fp in e2e["false_positives"]:
            hn_tag = f" [Hard Negative: {fp['hard_negative_id']}]" if fp.get("hard_negative_id") else " [비정답 일반 쌍]"
            lines.append(f"  - `{fp['pair'][0]} ↔ {fp['pair'][1]}`{hn_tag} ({fp.get('severity', '')}): {fp.get('summary', '')}")

    lines.extend([
        "",
        "### 2.2 판별기 단독 20쌍 벤치마크 (Positive 10 + Hard Negative 10)",
        f"- **혼동 행렬**: `TP={iso['TP']}`, `FN={iso['FN']}`, `FP={iso['FP']}`, `TN={iso['TN']}` → **Recall = {iso['recall_pct']}%**, **Precision = {iso['precision_pct']}%**, **F1 = {iso['f1_pct']}%**",
        f"- **단독 미탐(FN)**: `{[x['id'] for x in iso['missed_conflicts_fn']] or '없음'}`",
        f"- **단독 오탐(FP)**: `{[x['id'] for x in iso['false_positives_fp']] or '없음'}`",
        "",
        "---",
        "",
        "## 3. 모듈 B · 모듈 C 상세 결과",
        "",
        "### 3.1 모듈 B — 변경분(Diff) 분류",
        f"- **전수 정확도**: **{mb['accuracy_pct']}%** (`{mb['correct_count']}/{mb['total_evaluated']}`)",
        f"- **1단계 해시 스킵**: {mb['hash_exact_skipped']}건 / 전체 중복 제거율 **{mb['dedup_ratio_pct']}%**",
        f"- **2단계 LLM 난이도 구간(표현 변형 3건 + 실질 변경 6건)**: **{mb['llm_hard_subset_accuracy_pct']}%** (`{mb['llm_hard_subset_detail']}`)",
        f"- **오분류 상세**: `{mb['errors'] or '없음'}`",
        "",
        "### 3.2 모듈 C — 4종 사양서 생성 및 무결성 검증",
        f"- **생성 규모**: 대상 CRS **{metrics['module_c_summary']['target_crs_count']}건** → `SyRS` {metrics['module_c_summary']['syrs_count']}건, `SRS` {metrics['module_c_summary']['srs_count']}건, `SyRTS` {metrics['module_c_summary']['syrts_count']}건, `SRTS` {metrics['module_c_summary']['srts_count']}건",
        f"- **ID 참조 오류율**: **{mc['id_integrity']['invalid_id_rate_pct']}%** (`{mc['id_integrity']['invalid_count']}/{mc['id_integrity']['total_references']}`)",
        f"- **핵심 수치 보존율**: **{mc['parameter_fidelity']['fidelity_pct']}%** (`{mc['parameter_fidelity']['preserved_parameters']}/{mc['parameter_fidelity']['total_checked_parameters']}`)",
    ])
    if mc["parameter_fidelity"]["missing_details"]:
        lines.append("- **누락 수치 상세**:")
        for m in mc["parameter_fidelity"]["missing_details"]:
            lines.append(f"  - `{m}`")

    lines.extend([
        "",
        "---",
        "",
        "## 4. 실행 성능 및 비용",
        f"- **총 소요 시간**: {metrics['elapsed_sec']}초",
        f"- **API 통계**: 신규 호출 `{metrics['api_stats']['api_calls']}회`, 캐시 히트 `{metrics['api_stats']['cache_hits']}회`, 입력 `{metrics['api_stats']['prompt_tokens']:,}` 토큰, 출력 `{metrics['api_stats']['output_tokens']:,}` 토큰",
        f"- **추정 API 비용**: 약 ₩{metrics['est_cost_krw']:,}",
    ])

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    t0 = time.time()
    v1_cards = [c.to_dict() for c in parse_directory(HOLDOUT_V1_DIR, version="v1")]
    v2_cards = [c.to_dict() for c in parse_directory(HOLDOUT_V2_DIR, version="v2")]
    v2_map = {c["req_id"]: c for c in v2_cards}
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    bms_metrics = json.loads(BMS_METRICS_PATH.read_text(encoding="utf-8")) if BMS_METRICS_PATH.exists() else {}

    client = GeminiClient(use_cache=True)
    print(f"[Hold-out Eval] Frozen Engine | v1={len(v1_cards)}, v2={len(v2_cards)}", flush=True)

    # ------------------------------------------------------------------
    # 1. 모듈 A — End-to-End 메인 평가 (정답 미제공, RAG max_pairs=50)
    # ------------------------------------------------------------------
    print("[1/4] Building HybridRAGStore (use_embeddings=True) & running End-to-End Module A...", flush=True)
    v2_rag = HybridRAGStore(v2_cards, llm_client=client, use_embeddings=True)
    e2e_pairs = generate_candidate_pairs(v2_cards, v2_rag, max_pairs=50)
    e2e_pair_sets = {frozenset([a["req_id"], b["req_id"]]) for a, b in e2e_pairs}

    res_a_e2e = check_consistency(
        v2_cards,
        client,
        candidate_pairs=e2e_pairs,
        batch_size=4,
        model_override="gemini-4-neon",
    )

    gt_pos_map = {frozenset(c["pair"]): c for c in gt["conflicts"]}
    gt_hn_map = {frozenset(h["pair"]): h for h in gt["non_conflicts_hard_negative"]}

    e2e_pred_map = {frozenset([c["id_a"], c["id_b"]]): c for c in res_a_e2e["conflicts"]}

    e2e_tp, e2e_missed_rag, e2e_missed_llm = [], [], []
    rag_hits = 0
    for c in gt["conflicts"]:
        ps = frozenset(c["pair"])
        in_rag = ps in e2e_pair_sets
        if in_rag:
            rag_hits += 1
        if ps in e2e_pred_map:
            e2e_tp.append(c["id"])
        elif not in_rag:
            e2e_missed_rag.append({"id": c["id"], "pair": c["pair"], "summary": c["summary"]})
        else:
            e2e_missed_llm.append({"id": c["id"], "pair": c["pair"], "summary": c["summary"]})

    e2e_fp = []
    for ps, pred in e2e_pred_map.items():
        if ps not in gt_pos_map:
            hn_info = gt_hn_map.get(ps)
            e2e_fp.append({
                "pair": [pred["id_a"], pred["id_b"]],
                "severity": pred.get("severity", ""),
                "summary": pred.get("summary", ""),
                "hard_negative_id": hn_info["id"] if hn_info else None,
            })

    tp_e, fn_e, fp_e = len(e2e_tp), len(e2e_missed_rag) + len(e2e_missed_llm), len(e2e_fp)
    rec_e = round(tp_e / max(tp_e + fn_e, 1) * 100, 2)
    prec_e = round(tp_e / max(tp_e + fp_e, 1) * 100, 2)
    f1_e = round(2 * prec_e * rec_e / max(prec_e + rec_e, 1e-9), 2)

    metrics_a_e2e = {
        "total_rag_pairs": len(e2e_pairs),
        "rag_candidate_hits": f"{rag_hits}/{len(gt['conflicts'])}",
        "rag_candidate_recall_pct": round(rag_hits / max(len(gt["conflicts"]), 1) * 100, 2),
        "TP": tp_e,
        "FN": fn_e,
        "FP": fp_e,
        "recall_pct": rec_e,
        "precision_pct": prec_e,
        "f1_pct": f1_e,
        "missed_in_rag": e2e_missed_rag,
        "missed_in_llm": e2e_missed_llm,
        "false_positives": e2e_fp,
    }
    print(f"  -> [E2E] RAG={metrics_a_e2e['rag_candidate_hits']} | TP={tp_e}, FN={fn_e}, FP={fp_e} | Recall={rec_e}%, Precision={prec_e}%", flush=True)

    # ------------------------------------------------------------------
    # 2. 모듈 A — 비교 분석용 20쌍 판별기 단독 평가
    # ------------------------------------------------------------------
    print("[2/4] Running isolated 20-pair classifier benchmark (Pos 10 + Hard Neg 10)...", flush=True)
    bench_pairs = [(v2_map[c["pair"][0]], v2_map[c["pair"][1]]) for c in gt["conflicts"]] + [
        (v2_map[h["pair"][0]], v2_map[h["pair"][1]]) for h in gt["non_conflicts_hard_negative"]
    ]
    res_a_iso = check_consistency(
        v2_cards,
        client,
        candidate_pairs=bench_pairs,
        batch_size=4,
        model_override="gemini-4-neon",
    )
    iso_pred_sets: Set[frozenset] = {frozenset([c["id_a"], c["id_b"]]) for c in res_a_iso["conflicts"]}
    iso_tp, iso_fn, iso_fp, iso_tn = [], [], [], []
    for c in gt["conflicts"]:
        if frozenset(c["pair"]) in iso_pred_sets:
            iso_tp.append(c["id"])
        else:
            iso_fn.append({"id": c["id"], "pair": c["pair"], "summary": c["summary"]})
    for h in gt["non_conflicts_hard_negative"]:
        if frozenset(h["pair"]) in iso_pred_sets:
            iso_fp.append({"id": h["id"], "pair": h["pair"], "reason": h["reason"]})
        else:
            iso_tn.append(h["id"])

    tp_i, fn_i, fp_i, tn_i = len(iso_tp), len(iso_fn), len(iso_fp), len(iso_tn)
    rec_i = round(tp_i / max(tp_i + fn_i, 1) * 100, 2)
    prec_i = round(tp_i / max(tp_i + fp_i, 1) * 100, 2)
    f1_i = round(2 * prec_i * rec_i / max(prec_i + rec_i, 1e-9), 2)
    metrics_a_iso = {
        "total_pairs": len(bench_pairs),
        "TP": tp_i,
        "FN": fn_i,
        "FP": fp_i,
        "TN": tn_i,
        "recall_pct": rec_i,
        "precision_pct": prec_i,
        "f1_pct": f1_i,
        "missed_conflicts_fn": iso_fn,
        "false_positives_fp": iso_fp,
    }
    print(f"  -> [Isolated 20p] TP={tp_i}, FN={fn_i}, FP={fp_i}, TN={tn_i} | Recall={rec_i}%, Precision={prec_i}%", flush=True)

    # ------------------------------------------------------------------
    # 3. 모듈 B — 변경분(Diff) 4클래스 분류 전수 평가
    # ------------------------------------------------------------------
    print("[3/4] Running Module B (Diff Analyzer)...", flush=True)
    res_b = analyze_diff(v1_cards, v2_cards, [], llm_client=client, batch_size=8)
    pred_diff = {d["req_id"]: d["status"] for d in res_b["diff_items"]}
    gt_diff = gt["diff_labels"]
    correct_all, llm_total, llm_correct = 0, 0, 0
    diff_errors = []
    for rid, info in gt_diff.items():
        gt_st = info["status"]
        pr_st = pred_diff.get(rid, "MISSING")
        if pr_st == gt_st:
            correct_all += 1
        else:
            diff_errors.append({"req_id": rid, "gt": gt_st, "pred": pr_st, "subtype": info.get("subtype")})
        if info.get("subtype") in ("wording_or_format_only", "semantic_change"):
            llm_total += 1
            if pr_st == gt_st:
                llm_correct += 1

    metrics_b = {
        "total_evaluated": len(gt_diff),
        "correct_count": correct_all,
        "accuracy_pct": round(correct_all / max(len(gt_diff), 1) * 100, 2),
        "llm_hard_subset_accuracy_pct": round(llm_correct / max(llm_total, 1) * 100, 2),
        "llm_hard_subset_detail": f"{llm_correct}/{llm_total}",
        "dedup_ratio_pct": res_b["summary"]["dedup_ratio_pct"],
        "hash_exact_skipped": res_b["summary"]["hash_exact_skipped"],
        "errors": diff_errors,
    }
    print(f"  -> [Module B] Accuracy={metrics_b['accuracy_pct']}% ({correct_all}/{len(gt_diff)}), Hard={metrics_b['llm_hard_subset_detail']}", flush=True)

    # ------------------------------------------------------------------
    # 4. 모듈 C — 4종 사양서 생성 + validator 엄밀 검증
    # ------------------------------------------------------------------
    target_ids = [
        d["req_id"] for d in res_b["diff_items"]
        if d["status"] in ("ADDED", "MODIFIED") and d["req_id"] in v2_map
    ]
    target_cards = [v2_map[rid] for rid in target_ids]
    print(f"[4/4] Running Module C (Spec Generator & Validator) on {len(target_cards)} items...", flush=True)
    res_c = generate_specs_and_rtm(
        target_crs_cards=target_cards,
        llm_client=client,
        critical_crs_ids=set(res_a_e2e.get("critical_crs_ids", [])),
        major_crs_ids=set(res_a_e2e.get("major_crs_ids", [])),
        baseline_srs_rag=None,
        batch_size=5,
        max_items=None,
    )
    validation = validate_pipeline_outputs(v2_cards, target_ids, res_c, res_a_e2e)
    print(
        f"  -> [Module C] InvalidID={validation['id_integrity']['invalid_id_rate_pct']}%, "
        f"ParamFidelity={validation['parameter_fidelity']['fidelity_pct']}% "
        f"({validation['parameter_fidelity']['preserved_parameters']}/{validation['parameter_fidelity']['total_checked_parameters']}), "
        f"Trace={validation['traceability_coverage']['coverage_pct']}%",
        flush=True,
    )

    elapsed = round(time.time() - t0, 1)
    metrics = {
        "evaluated_at": str(date.today()),
        "engine_frozen": True,
        "dataset": {
            "domain": gt["domain"],
            "v1_total": len(v1_cards),
            "v2_total": len(v2_cards),
        },
        "module_a_e2e": metrics_a_e2e,
        "module_a_isolated_20pairs": metrics_a_iso,
        "module_b": metrics_b,
        "module_c_summary": {
            "target_crs_count": len(target_cards),
            "syrs_count": len(res_c["syrs"]),
            "srs_count": len(res_c["srs"]),
            "syrts_count": len(res_c["syrts"]),
            "srts_count": len(res_c["srts"]),
        },
        "module_c_validation": validation,
        "elapsed_sec": elapsed,
        "api_stats": dict(client.stats),
        "est_cost_krw": _estimate_cost_krw(client.stats),
    }

    OUT_METRICS.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    write_holdout_report(metrics, bms_metrics, OUT_REPORT)
    print(f"\n[DONE] Elapsed={elapsed}s | API Calls={client.stats['api_calls']} | Est. Cost=₩{metrics['est_cost_krw']}", flush=True)
    print(f"Saved: {OUT_METRICS} & {OUT_REPORT}", flush=True)


if __name__ == "__main__":
    main()
