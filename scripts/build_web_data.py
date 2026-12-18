"""
V-SPEC 웹 대시보드용 정적 데이터 번들 생성기.

읽기 전용으로 기존 스냅샷·원본 사양서·평가 지표·휴먼 검수 로그를 수집해
`public/data/vspec_data.json` 단일 번들로 패키징합니다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.parser import RequirementCard, parse_directory, parse_file

MAX_UNCHANGED_DESC_LEN = 320
MAX_BUNDLE_BYTES = 1_500_000


def _load_json_safe(path: Path) -> Optional[Any]:
    if not path.is_file():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _truncate(text: str, limit: int = MAX_UNCHANGED_DESC_LEN) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _build_bms_snapshot() -> Dict[str, Any]:
    snap_path = ROOT_DIR / "data" / "cache" / "default_snapshot.json"
    snap = _load_json_safe(snap_path)
    if not isinstance(snap, dict):
        raise FileNotFoundError(f"스냅샷 파일을 찾을 수 없습니다: {snap_path}")

    # 원본 v1/v2 문서를 읽기 전용으로 파싱하여 Diff 및 모순 원문 보강
    v1_cards: List[RequirementCard] = parse_directory(ROOT_DIR / "data" / "v1_baseline", version="v1")
    v2_cards: List[RequirementCard] = parse_directory(ROOT_DIR / "data" / "v2_new", version="v2")
    v1_map = {c.req_id: c for c in v1_cards}
    v2_map = {c.req_id: c for c in v2_cards}

    # res_a 보강 (all_judgments는 용량 최적화를 위해 제외하고 핵심 충돌 목록 유지)
    raw_res_a = snap.get("res_a", {})
    enriched_conflicts: List[Dict[str, Any]] = []
    for item in raw_res_a.get("conflicts", []):
        c = dict(item)
        id_a = c.get("id_a", "")
        id_b = c.get("id_b", "")
        card_a = v2_map.get(id_a) or v1_map.get(id_a)
        card_b = v2_map.get(id_b) or v1_map.get(id_b)
        if not c.get("desc_a") and card_a:
            c["desc_a"] = card_a.description
        if not c.get("title_a") and card_a:
            c["title_a"] = card_a.title
        if not c.get("desc_b") and card_b:
            c["desc_b"] = card_b.description
        if not c.get("title_b") and card_b:
            c["title_b"] = card_b.title
        enriched_conflicts.append(c)

    res_a = {
        "candidate_pairs_checked": raw_res_a.get("candidate_pairs_checked", 0),
        "conflicts_count": raw_res_a.get("conflicts_count", len(enriched_conflicts)),
        "conflicts": enriched_conflicts,
        "critical_crs_ids": raw_res_a.get("critical_crs_ids", []),
        "major_crs_ids": raw_res_a.get("major_crs_ids", []),
    }

    # res_b diff_items 원문 보강
    raw_res_b = snap.get("res_b", {})
    enriched_diff_items: List[Dict[str, Any]] = []
    for item in raw_res_b.get("diff_items", []):
        d = dict(item)
        req_id = d.get("req_id", "")
        status = str(d.get("status", "")).upper()
        c1 = v1_map.get(req_id)
        c2 = v2_map.get(req_id)

        if status in {"MODIFIED", "ADDED", "DELETED"}:
            d["v1_title"] = c1.title if c1 else ""
            d["v1_desc"] = c1.description if c1 else ""
            d["v2_title"] = c2.title if c2 else ""
            d["v2_desc"] = c2.description if c2 else ""
        else:
            # UNCHANGED는 번들 크기(<=1.5MB) 유지를 위해 v1_desc를 320자 이내로 축약
            d["v1_title"] = c1.title if c1 else (c2.title if c2 else d.get("title", ""))
            d["v1_desc"] = _truncate(c1.description if c1 else (c2.description if c2 else ""))
            d["v2_title"] = c2.title if c2 else d["v1_title"]
            d["v2_desc"] = ""

        enriched_diff_items.append(d)

    res_b = {
        "summary": raw_res_b.get("summary", {}),
        "diff_items": enriched_diff_items,
        "srs_impacts": raw_res_b.get("srs_impacts", []),
    }

    res_c = snap.get("res_c", {})

    bms_snapshot: Dict[str, Any] = {
        "target_ecu": snap.get("target_ecu", "EV High-Voltage BMS"),
        "res_a": res_a,
        "res_b": res_b,
        "res_c": res_c,
        "validation": snap.get("validation", {}),
        "api_stats": snap.get("api_stats", {}),
        "model": snap.get("model", ""),
        "elapsed_sec": snap.get("elapsed_sec", 0.0),
        "est_cost_krw": snap.get("est_cost_krw", 0),
        "is_snapshot": bool(snap.get("is_snapshot", True)),
    }
    return bms_snapshot


def _build_vcu_demo() -> Dict[str, Any]:
    candidate_dirs = [
        ROOT_DIR / "data" / "demo_vcu",
        ROOT_DIR / "demo_samples",
    ]
    v1_path: Optional[Path] = None
    v2_path: Optional[Path] = None
    for folder in candidate_dirs:
        p1 = folder / "VCU_CRS_v1.docx"
        p2 = folder / "VCU_CRS_v2.docx"
        if p1.is_file() and p2.is_file():
            v1_path, v2_path = p1, p2
            break

    v1_cards = [c.to_dict() for c in parse_file(v1_path, version="v1")] if v1_path else []
    v2_cards = [c.to_dict() for c in parse_file(v2_path, version="v2")] if v2_path else []

    return {
        "target_ecu": "VCU (Vehicle Control Unit)",
        "source_files": {
            "v1": v1_path.name if v1_path else None,
            "v2": v2_path.name if v2_path else None,
        },
        "v1_cards": v1_cards,
        "v2_cards": v2_cards,
    }


def _summarize_external_holdout(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None

    t1 = raw.get("track1", {}) or {}
    t2 = raw.get("track2", {}) or {}
    t1_a_score = t1.get("a_score", {}) or {}
    t2_e2e = t2.get("e2e", {}) or {}
    t2_cls = t2.get("classifier", {}) or {}

    def _compact_score(score: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "checked": score.get("checked"),
            "judged_count": score.get("judged_count"),
            "positives_retrieved": score.get("positives_retrieved"),
            "candidate_recall": score.get("candidate_recall"),
            "candidate_recall_pct": round(score["candidate_recall"] * 100, 2)
            if isinstance(score.get("candidate_recall"), (int, float))
            else None,
            "tp": score.get("tp"),
            "fn": score.get("fn"),
            "fp": score.get("fp"),
            "precision": score.get("precision"),
            "precision_pct": round(score["precision"] * 100, 2)
            if isinstance(score.get("precision"), (int, float))
            else None,
            "recall": score.get("recall"),
            "recall_pct": round(score["recall"] * 100, 2)
            if isinstance(score.get("recall"), (int, float))
            else None,
            "hard_negatives_checked": score.get("hard_negatives_checked"),
            "hard_negative_fp": score.get("hard_negative_fp"),
        }

    return {
        "parser_history": raw.get("parser_history"),
        "estimated_krw": raw.get("estimated_krw"),
        "measured_subtotal_krw": raw.get("measured_subtotal_krw"),
        "actual_cost_krw": raw.get("actual_cost_krw"),
        "elapsed_sec": raw.get("elapsed_sec"),
        "usage": raw.get("usage"),
        "usage_by_model": raw.get("usage_by_model"),
        "track1": {
            "scope": t1.get("scope"),
            "quick": t1.get("quick"),
            "a_fpr": t1.get("a_fpr"),
            "a_score": _compact_score(t1_a_score),
            "b_accuracy": t1.get("b_accuracy"),
            "b_accuracy_pct": round(t1["b_accuracy"] * 100, 2)
            if isinstance(t1.get("b_accuracy"), (int, float))
            else None,
            "confusion": t1.get("confusion"),
            "errors": t1.get("errors"),
            "c_summary": t1.get("c_summary"),
            "validation": t1.get("validation"),
            "technical_terms": t1.get("technical_terms"),
        },
        "track2": {
            "scope": t2.get("scope"),
            "e2e": _compact_score(t2_e2e),
            "classifier": _compact_score(t2_cls),
        },
    }


def _build_eval_metrics() -> Dict[str, Any]:
    eval_dir = ROOT_DIR / "eval"

    bms_raw = _load_json_safe(eval_dir / "eval_metrics.json")
    if isinstance(bms_raw, dict):
        # 로컬 절대 경로 정보 제거
        bms_metrics = {k: v for k, v in bms_raw.items() if k != "exported_files"}
    else:
        bms_metrics = None

    obc_raw = _load_json_safe(eval_dir / "obc_eval_metrics.json")
    if obc_raw is None:
        obc_raw = _load_json_safe(eval_dir / "holdout_eval_metrics.json")

    ext_before_raw = _load_json_safe(eval_dir / "external_holdout_before_metrics.json")
    ext_after_raw = _load_json_safe(eval_dir / "external_holdout_metrics.json")

    return {
        "bms": bms_metrics,
        "obc": obc_raw,
        "external_holdout_before": _summarize_external_holdout(ext_before_raw),
        "external_holdout_after": _summarize_external_holdout(ext_after_raw),
        "metadata": {
            "cost_note": "estimated_krw는 사전 상한 추정치이며, actual_cost_krw / measured_subtotal_krw가 토큰 실측 비용입니다.",
            "manual_baseline_note": "수작업 기준(20~40분/건)은 문헌/업계 기준 범위 가정치이며, AI+검수 시간은 실측 로그 기반입니다.",
        },
    }


def _build_human_review_logs() -> List[Dict[str, Any]]:
    logs = _load_json_safe(ROOT_DIR / "eval" / "human_review_log.json")
    if isinstance(logs, list):
        return logs
    return []


def build_web_data() -> Path:
    bundle = {
        "bms_snapshot": _build_bms_snapshot(),
        "vcu_demo": _build_vcu_demo(),
        "eval_metrics": _build_eval_metrics(),
        "human_review_logs": _build_human_review_logs(),
    }

    out_path = ROOT_DIR / "public" / "data" / "vspec_data.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # 용량 최적화를 위해 separators=(',', ':')로 컴팩트하게 저장
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    out_path.write_text(payload, encoding="utf-8")

    size_bytes = out_path.stat().st_size
    print(f"[OK] Generated {out_path} ({size_bytes:,} bytes / {size_bytes / 1024:.1f} KB)")
    if size_bytes > MAX_BUNDLE_BYTES:
        print(f"[WARN] Bundle exceeds {MAX_BUNDLE_BYTES:,} bytes!")

    bms = bundle["bms_snapshot"]
    vcu = bundle["vcu_demo"]
    ext_after = (bundle["eval_metrics"].get("external_holdout_after") or {}).get("track2", {}).get("e2e", {})
    print(
        f"  - BMS: conflicts={len(bms['res_a']['conflicts'])}, "
        f"diff={len(bms['res_b']['diff_items'])}, rtm={len(bms['res_c']['rtm'])}"
    )
    print(f"  - VCU Demo: v1={len(vcu['v1_cards'])}, v2={len(vcu['v2_cards'])}")
    print(f"  - External Holdout After E2E: recall={ext_after.get('recall_pct')}%, precision={ext_after.get('precision_pct')}%")
    print(f"  - Human Review Logs: {len(bundle['human_review_logs'])}")
    return out_path


if __name__ == "__main__":
    build_web_data()
