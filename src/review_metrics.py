"""Fixed-row specification review metrics and local JSON history."""
import json
import math
import os
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Dict, List, Optional


TABLES = ("rtm", "syrs", "srs", "syrts", "srts")
_LOG_LOCK = Lock()


def compute_review_diff(before_res_c: Dict, after_res_c: Dict,
                        target_crs_ids: Optional[List[str]] = None) -> Dict:
    """Compare fixed editor positions, keeping the original scope even for ID edits."""
    scope = None if target_crs_ids is None else set(target_crs_ids)
    reviewed, changes = set(), []
    rows = cells = edited_rows = edited_cells = chars = matches = 0
    for table in TABLES:
        parent = "crs_id" if table == "rtm" else "parent_crs_id"
        pairs = zip_longest(before_res_c.get(table, []), after_res_c.get(table, []), fillvalue={})
        for index, (old, new) in enumerate(pairs):
            row = old or new
            crs = row.get(parent, "")
            if scope is not None and crs not in scope:
                continue
            if crs:
                reviewed.add(crs)
            row_id = row.get("req_id") or row.get("test_id") or row.get("crs_id") or str(index)
            rows += 1
            changed = False
            for field in dict.fromkeys([*old, *new]):
                cells += 1
                a, b = old.get(field, ""), new.get(field, "")
                x, y = str(a), str(b)
                chars += len(x) + len(y)
                if a == b and field in old and field in new:
                    matches += 2 * len(x)
                    continue
                changed = True
                edited_cells += 1
                matches += sum(2 * m.size for m in SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks())
                if len(changes) < 100:
                    changes.append(dict(table=table, row_id=row_id, crs_id=crs, field=field,
                                        before=a, after=b))
            edited_rows += int(changed)
    # Length-weighted similarity prevents text in unrelated fields from matching.
    ratio = matches / chars if chars else 1.0
    return dict(reviewed_crs_count=len(reviewed), total_rows=rows, edited_rows=edited_rows,
                total_cells=cells, edited_cells=edited_cells,
                cell_edit_rate_pct=round(100 * edited_cells / cells, 2) if cells else 0.0,
                char_edit_rate_pct=round((1 - ratio) * 100, 2), changes=changes)


def build_time_comparison(review_sec: float, reviewed_crs_count: int, ai_sec_for_scope: float,
                          baseline_low_min_per_crs: float = 20.0,
                          baseline_high_min_per_crs: float = 40.0) -> Dict:
    low, high = baseline_low_min_per_crs, baseline_high_min_per_crs
    if (not all(math.isfinite(v) for v in (review_sec, ai_sec_for_scope, low, high))
            or min(review_sec, ai_sec_for_scope, reviewed_crs_count) < 0 or not 0 < low <= high):
        raise ValueError("시간과 건수는 음수가 될 수 없으며 기준 범위는 0 < 하한 ≤ 상한이어야 합니다.")
    total = review_sec + ai_sec_for_scope
    label = "문헌/업계 기준 범위" if (low, high) == (20, 40) else "직접 입력 기준 범위"
    result = dict(ai_gen_sec=ai_sec_for_scope, human_review_edit_sec=review_sec, ai_plus_human_sec=total,
                  per_crs_ai_plus_human_min=round(total / 60 / reviewed_crs_count, 2) if reviewed_crs_count else None,
                  baseline_label=f"{label} ({low:g}~{high:g}분/건 · V-모델 4종 사양서+RTM 수작업)")
    for name, minutes in (("low", low), ("high", high)):
        manual = minutes * reviewed_crs_count
        result[f"manual_{name}_min"] = manual
        result[f"time_reduction_{name}_pct"] = round((manual * 60 - total) / (manual * 60) * 100, 1) if manual else None
    return result


def load_review_logs(log_path: Path) -> List[Dict]:
    try:
        text = log_path.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        return []
    logs = json.loads(text) if text else []
    if not isinstance(logs, list) or not all(isinstance(item, dict) for item in logs):
        raise ValueError("검수 이력 형식이 올바르지 않습니다.")
    return logs


def save_review_session(log_path: Path, session_record: Dict) -> List[Dict]:
    """Serialize Streamlit session writes and replace only after a complete write."""
    with _LOG_LOCK:
        logs = load_review_logs(log_path)
        logs.append(session_record)
        content = json.dumps(logs, ensure_ascii=False, indent=2, allow_nan=False)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=log_path.parent, delete=False) as tmp:
            path = Path(tmp.name)
        try:
            path.write_text(content, encoding="utf-8")
            os.replace(path, log_path)
        finally:
            path.unlink(missing_ok=True)
        return logs
