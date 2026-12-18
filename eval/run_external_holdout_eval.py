"""External holdout evaluation. Use --dry-run for local validation without credentials."""
import argparse
from collections import Counter
import hashlib
import json
from math import ceil
from copy import copy
from threading import Lock
from time import perf_counter
from types import SimpleNamespace
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from src.parser import RequirementCard, compute_quick_hash_diff, parse_directory

ROOT = HERE.parent / "data" / "holdout_external"
A = "gemini-4-hydrogen"
FLASH = "gemini-3.8-flash"
EMBED = "gemini-embedding-001"
# USD per million tokens. Embedding price is a planning allowance.
RATES = {A: (0.50, 3.00), FLASH: (0.30, 2.50), EMBED: (0.15, 0)}
MODELS = {"module_a_consistency": A, "module_b_diff": FLASH, "module_c_spec_gen": FLASH}
LIMITS = (24, 36, 12)
MAX_ITEMS = 20
THINK = 512
HISTORY = "ModeManagement R21-11 79 → 138 (+59 숫자 인용 복구), v1 234 → 293, v2 314"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_model(model, expected):
    if "neon" in model.lower() or model != expected or model not in RATES:
        raise ValueError(f"Blocked model {model}")


def _estimate_cost_krw(model, inputs, outputs, calls):
    check_model(model, model)
    pin, pout = RATES[model]
    return (inputs * pin + (outputs + calls * THINK) * pout) * 1400 / 1_000_000


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pair(row):
    return tuple(sorted((row["id_a"], row["id_b"])))


def index(cards):
    result = {c["req_id"]: c for c in cards}
    require(len(result) == len(cards), "Duplicate ID")
    return result


def load_inputs():
    sources = (ROOT / "SOURCES.md").read_text(encoding="utf-8")
    pdfs = list(ROOT.glob("v[12]_*/*.pdf"))
    require(len(pdfs) == 6, "Expected six PDFs")
    for pdf in pdfs:
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        require(any(pdf.name in line and digest in line for line in sources.splitlines()), pdf.name)
    v1, v2 = [read_json(ROOT / f"parsed_v{i}.json") for i in (1, 2)]
    overlay = [c.to_dict() for c in parse_directory(ROOT / "v2_overlay", "v2")]
    require((len(v1), len(v2), len(overlay)) == (293, 314, 12), "Unexpected card counts")
    old, new = index(v1), index(v2)
    index(v2 + overlay)
    oids = set(index(overlay))
    require(oids == {f"OEM-GW-{i:03}" for i in range(1, 13)}, "OEM ID mismatch")
    truth = read_json(HERE / "external_holdout_ground_truth.json")
    one, two = truth["track1"], truth["track2"]
    labels = {k: v["status"] for k, v in index(one["diff_labels"]).items()}
    require(labels.keys() == old.keys() | new.keys(), "Diff coverage")
    for rid, label in labels.items():
        allowed = {"UNCHANGED", "MODIFIED"}
        if rid not in old:
            allowed = {"ADDED"}
        elif rid not in new:
            allowed = {"DELETED"}
        require(label in allowed, rid)
    for rid, terms in one["expected_parameters"].items():
        require(labels[rid] in {"MODIFIED", "ADDED"} and terms, rid)
        text = new[rid]["title"] + " " + new[rid]["description"]
        require(all(t.lower() in text.lower() for t in terms), rid)
    pos, neg = two["conflicts"], two["non_conflicts_hard_negative"]
    require(len(pos) == len(neg) == 6 and {p["id_a"] for p in pos + neg} == oids, "Pair coverage")
    for row in pos + neg:
        require(row["id_b"] in new and row["id_b"].startswith(("SRS_Eth_", "SRS_ModeMgm_", "SRS_Wdg_")), row)
    quick = compute_quick_hash_diff(*[[RequirementCard(**c) for c in cards] for cards in (v1, v2)])
    return v1, v2, overlay, quick, labels, one["expected_parameters"], set(map(pair, pos)), set(map(pair, neg))


def plan(v2, pool, quick):
    # Two independent indexes. The engine reuses query_req_id vectors.
    embed_inputs = sum(ceil(len(" ".join([c["req_id"], c["domain"], c["title"],
                                        c["description"], *c["parameters"]]).encode()) / 2) + 12
                       for c in v2 + pool)
    rows = [("Embedding", EMBED, ceil(len(v2)/50) + ceil(len(pool)/50), embed_inputs, 0)]
    # Per-batch allowances include instructions and serialized payload.
    for name, size in zip(("A/T1", "A/T2-E2E", "A/T2-only"), LIMITS):
        n = ceil(size / 4)
        rows.append((name, A, n, n * 5200, n * 2000))
    n = ceil(quick["modified_candidates"] / 8)
    rows.append(("B/T1", FLASH, n, n * 6500, n * 1800))
    n = ceil(MAX_ITEMS / 5)
    rows.append(("C/T1", FLASH, n, n * 4800, n * 7500))
    cost = 0
    for name, model, calls, inputs, outputs in rows:
        price = _estimate_cost_krw(model, inputs, outputs, calls)
        cost += price
        print(f"{name:12} {model:21} {calls:2} calls  in={inputs:6} out={outputs:5} "
              f"thinking={0 if model == EMBED else calls*THINK:4}  ₩{price:.2f}")
    print(f"Total {sum(r[2] for r in rows)} calls, "
          f"{sum(i+o+(0 if m == EMBED else n*THINK) for _,m,n,i,o in rows):,} tokens, "
          f"₩{cost:.2f} (USD/KRW 1400, embedding allowance $0.15/M)")
    return cost


FIELDS = ("api_calls", "cache_hits", "prompt_tokens", "output_tokens", "thoughts_tokens")


def ratio(n, d):
    return n / d if d else None


class GuardedClient:
    def __init__(self, client):
        self.client = client
        self.lock = Lock()
        self.usage = {m: dict.fromkeys(FIELDS, 0) for m in RATES}
        self.incomplete = set()

    def _record(self, model, delta, incomplete=False):
        with self.lock:
            for k in FIELDS:
                self.usage[model][k] += delta.get(k, 0)
            if incomplete or (delta.get("api_calls") and not delta.get("prompt_tokens")):
                self.incomplete.add(model)

    def generate_json(self, *, namespace, model_override, **kwargs):
        check_model(model_override, MODELS[namespace])
        # Isolate counters per parallel batch while sharing the SDK transport and disk cache.
        worker = copy(self.client)
        worker.stats = dict.fromkeys(FIELDS, 0)
        response = worker.generate_json(namespace=namespace, model_override=model_override,
                                        thinking_budget=THINK, max_retries=1, **kwargs)
        self._record(model_override, worker.stats)
        if namespace == "module_a_consistency":
            rows = response.get("results") if isinstance(response, dict) else None
            # The frozen checker dereferences pair_index and severity before score_a.
            return {"results": [r for r in rows if isinstance(r, dict)
                                and type(r.get("pair_index")) is int
                                and type(r.get("is_conflict")) is bool
                                and isinstance(r.get("severity", ""), str)]
                    if isinstance(rows, list) else []}
        return response

    def embed_texts(self, texts, model=EMBED):
        check_model(model, EMBED)
        worker = copy(self.client)
        worker.stats = dict.fromkeys(FIELDS, 0)
        # The frozen embedding path counts cache hits only. Observe the very same
        # SDK responses, including all 50-item chunks, without extra requests.
        sdk = getattr(worker, "client", None)
        observed = Counter()

        def observe(**kwargs):
            response = sdk.models.embed_content(**kwargs)
            observed["api_calls"] += 1
            usage = getattr(response, "usage_metadata", None)
            tokens = getattr(usage, "prompt_token_count", None)
            if tokens is None:
                counts = [getattr(getattr(e, "statistics", None), "token_count", None)
                          for e in response.embeddings]
                if counts and all(n is not None for n in counts):
                    tokens = sum(counts)
            if tokens is None:
                observed["missing"] += 1
            else:
                observed["prompt_tokens"] += int(tokens)
            return response

        if sdk is not None:
            worker.client = SimpleNamespace(models=SimpleNamespace(embed_content=observe))
        result = worker.embed_texts(texts, model=model)
        require(result is not None and len(result) == len(texts), "Incomplete embeddings")
        if observed["api_calls"]:
            worker.stats["api_calls"] = observed["api_calls"]
            if not worker.stats["prompt_tokens"]:
                worker.stats["prompt_tokens"] = observed["prompt_tokens"]
        self._record(model, worker.stats, bool(observed["missing"]))
        return result

    def accounting(self):
        totals = {k: sum(row[k] for row in self.usage.values()) for k in FIELDS}
        for model, row in self.usage.items():
            row["actual_cost_krw"] = None if model in self.incomplete else _estimate_cost_krw(
                model, row["prompt_tokens"], row["output_tokens"] + row["thoughts_tokens"], 0)
        measured = sum(row["actual_cost_krw"] or 0 for row in self.usage.values())
        return dict(usage=totals, usage_by_model=self.usage, measured_subtotal_krw=measured,
                    actual_cost_krw=None if self.incomplete else measured)


def score_a(result, tested, pos, neg):
    def valid_rows(key):
        rows = result.get(key)
        if not isinstance(rows, list):
            return {}
        return {pair(r): r for r in rows if isinstance(r, dict)
                and all(isinstance(r.get(k), str) for k in ("id_a", "id_b"))
                and type(r.get("is_conflict", True if key == "conflicts" else None)) is bool
                and pair(r) in tested}

    judged = valid_rows("all_judgments")
    alerts = valid_rows("conflicts")
    hits = {p for p, row in judged.items() if row["is_conflict"]}
    hits.update(p for p, row in alerts.items() if row.get("is_conflict", True) and p not in judged)
    tp, fp = len(pos & hits), len(neg & hits)
    return dict(checked=len(tested), judged_count=len(judged), missing_judgments=sorted(tested - judged.keys()),
                positives_retrieved=len(pos & tested), candidate_recall=ratio(len(pos & tested), len(pos)),
                tp=tp, fn=len(pos - hits), fp=fp, precision=ratio(tp, tp + fp), recall=ratio(tp, len(pos)),
                hard_negatives_checked=len(neg & judged.keys()), hard_negative_fp=fp,
                unlabelled_alerts=sorted(hits - pos - neg), judgments=list(judged.values()),
                alerts=[judged.get(p) or alerts[p] for p in sorted(hits)])


def percent(value):
    return "—" if value is None else f"{value:.2%}"


def won(value):
    return "미확인" if value is None else f"₩{value:,.4f}"


def table(headers, rows):
    def line(cells):
        return "| " + " | ".join(str(x).replace("|", "&#124;").replace("\n", " ") for x in cells) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *map(line, rows)])


def comparison_rows(one, two):
    def historical(filename, label, a_key, retrieval):
        try:
            d = read_json(HERE / filename)
            a = d[a_key]
            rag = a["rag_candidate_hits"] if retrieval else a["rag_retrieval_coverage"]["conflict_hits"]
            c = d["module_c_validation"]
            return [label, d["dataset"]["v2_total"], rag, f"{a['recall_pct']}%",
                    f"{a['precision_pct']}%", f"{d['module_b']['accuracy_pct']}%",
                    f"{c['traceability_coverage']['coverage_pct']}%"]
        except (OSError, ValueError, KeyError, TypeError):
            return [label, "자료 확인 필요", "—", "—", "—", "—", "—"]

    e = two["e2e"]
    return [
        historical("eval_metrics.json", "조정 · EV BMS (판별기)", "module_a", False),
        historical("holdout_eval_metrics.json", "소규모 합성 · EV OBC (E2E)", "module_a_e2e", True),
        ["공식 AUTOSAR · Track 1", 314, "—", "—", "—", percent(one["b_accuracy"]),
         f"{one['validation']['traceability_coverage']['coverage_pct']}%"],
        ["공식 AUTOSAR + OEM · Track 2 (E2E)", 326, f"{e['positives_retrieved']}/6",
         percent(e["recall"]), percent(e["precision"]), "—", "—"]]


def priority_comparison(before, after):
    rows = []
    for key, path in (("e2e", "E2E"), ("classifier", "판별기 단독")):
        for label, data in (("Before", before), ("After", after)):
            score = data["track2"][key]
            coverage = "직접 입력"
            if key == "e2e":
                coverage = (f"{score['positives_retrieved']}/{score['tp'] + score['fn']} "
                            f"({percent(score['candidate_recall'])})")
            rows.append([label, path, coverage, score["tp"], score["fn"], score["fp"],
                         percent(score["recall"]), percent(score["precision"])])

    def track1_metrics(data):
        track = data["track1"]
        v = track["validation"]
        return {
            "A 판정 쌍": {pair(r) for r in track["a_score"]["judgments"]},
            "A 오탐률": percent(track["a_fpr"]),
            "B 정확도": percent(track["b_accuracy"]),
            "B 오분류 ID": set(track["errors"]),
            "C 대상 ID": set(track["c_targets"]),
            "C ID 오류율": f"{v['id_integrity']['invalid_id_rate_pct']}%",
            "C 수치 보존": fraction(v["parameter_fidelity"], "preserved_parameters", "total_checked_parameters")[0],
            "C 기술 코드 보존": fraction(track["technical_terms"], "preserved", "total")[0],
            "C 추적률": f"{v['traceability_coverage']['coverage_pct']}%",
        }

    previous, current = track1_metrics(before), track1_metrics(after)
    changes = []
    for name, old in previous.items():
        new = current[name]
        delta = "동일" if old == new else "변경"
        if isinstance(old, set):
            if old != new:
                delta = f"추가 {len(new-old)} · 제외 {len(old-new)}"
            old, new = len(old), len(new)
        changes.append([name, old, new, delta])

    def cost(data):
        if data["actual_cost_krw"] is None:
            return f"총액 미확인 (확인 소계 {won(data['measured_subtotal_krw'])})"
        return won(data["actual_cost_krw"])

    return [
        "## 6. 후보 우선순위 변경 전후 비교",
        "Before는 동결 커밋 `31d0800`의 모듈별 접두사 목록(`_LARGE_STD_PREFIXES`)을 사용했다. "
        "After는 출처 문서 규모와 표준 ID 형식을 기준으로 우선순위를 정한다.",
        "### Track 2 · 검색과 판별",
        table(["구분", "경로", "RAG 양성 포함률", "TP", "FN", "FP", "재현율", "정밀도"], rows),
        "### Track 1 · 공식 문서 평가 변화",
        table(["지표", "Before", "After", "변화"], changes),
        "Track 1은 모든 카드가 티어 3이므로 기존 예외 규칙에 따라 앞 50건에서 검색을 시작한다. "
        "판정 쌍이 달라진 경우 오탐률은 서로 다른 표본에서 측정한 값이다.",
        "### 실행별 비용",
        table(["항목", "사용량 환산액"], [["Before 실행", cost(before)], ["After 추가 실행", cost(after)]]),
        "추가 비용은 캐시를 재사용한 After 실행에서 새로 발생한 비용이다.",
    ]


def report_md(results):
    one, two = results["track1"], results["track2"]
    clean, v = one["a_score"], one["validation"]
    classes = ("UNCHANGED", "MODIFIED", "ADDED", "DELETED")
    lines = ["# 외부 요구사항 홀드아웃 평가", "## 1. 평가 개요",
             table(["항목", "내용"], [
                 ["평가 조건", "후보 우선순위만 변경 · 최대 모델 `gemini-4-hydrogen`"],
                 ["파서 보완", "1차 제목의 `[2]` 등 문헌 인용으로 59건 누락. " + HISTORY],
                 ["평가 범위", "Track 1은 공식 PDF 3쌍, Track 2는 신판 314건과 한국어 OEM 12건"]]),
             "## 2. 데이터셋별 비교",
             table(["데이터셋", "신판 건수", "RAG 양성 포함", "A 재현율", "A 정밀도", "B 정확도", "C 추적률"],
                   comparison_rows(one, two)),
             "EV BMS의 판별기 성능과 검색 포함률은 별도 실험이다. 표본과 후보 예산이 달라 직접 순위 비교에는 한계가 있다. "
             "대시는 평가 대상이 없거나 분모가 0인 경우다.",
             "## 3. Track 1 · 공식 문서", "### 모듈 B 변경 분류",
             f"정확도 {percent(one['b_accuracy'])} · 해시 일치 {one['quick']['unchanged_exact']}건",
             table(["정답 ＼ 예측", *classes],
                   [[k, *(one["confusion"].get(k, {}).get(j, 0) for j in classes)] for k in classes]),
             table(["오분류 ID", "정답", "예측"],
                   [[k, *x] for k, x in sorted(one["errors"].items())] or [["없음", "—", "—"]]),
             "### 모듈 A 정상 표준 오탐",
             f"후보 {clean['checked']}쌍 중 {clean['judged_count']}쌍 판정 · 유효 판정 기준 오탐률 {percent(one['a_fpr'])}",
             alert_table(clean["alerts"]), "### 모듈 C 사양서 및 추적성",
             f"예측 변경 ID 오름차순 상위 {len(one['c_targets'])}건. 기술 코드는 생성 본문과 시험 조건에서 확인했다.",
             table(["지표", "건수", "비율"], [
                 ["ID 오류", f"{v['id_integrity']['invalid_count']}/{v['id_integrity']['total_references']}",
                  f"{v['id_integrity']['invalid_id_rate_pct']}%"],
                 ["수치 보존", *fraction(v["parameter_fidelity"], "preserved_parameters", "total_checked_parameters")],
                 ["기술 코드 보존", *fraction(one["technical_terms"], "preserved", "total")],
                 ["추적 커버리지", *fraction(v["traceability_coverage"], "mapped_crs_count", "target_crs_count")]]),
             "## 4. Track 2 · 외부 문서 314건과 OEM 12건",
             "E2E는 최대 36쌍을 검색하고 판별기 단독은 정답 12쌍을 직접 입력했다. "
             "FN에는 검색 또는 응답에서 빠진 양성이 포함된다. FP와 정밀도는 라벨이 있는 쌍에 한정한다.",
             table(["경로", "판정/후보", "RAG 양성 포함률", "TP", "FN", "FP", "재현율", "정밀도", "미라벨 경보"],
                   [[name, f"{s['judged_count']}/{s['checked']}", percent(s["candidate_recall"]) if key == "e2e" else "직접 입력",
                     s["tp"], s["fn"], s["fp"], percent(s["recall"]), percent(s["precision"]), len(s["unlabelled_alerts"])]
                    for key, s in two.items() if key in ("e2e", "classifier")
                    for name in ["E2E" if key == "e2e" else "판별기 단독"]]),
             "### 미라벨 경보 · 검토 필요",
             alert_table([r for r in two["e2e"]["alerts"] if pair(r) in two["e2e"]["unlabelled_alerts"]]),
             "50건 이상 문서의 조항과 `SRS_` 또는 `RS_`로 시작하는 표준 ID는 티어 3으로 분류한다. "
             "Track 2에서는 OEM 요구사항을 검색의 출발점으로 삼고 공식 문서 조항은 비교 대상으로 유지한다.",
             "### 모듈 A 판정 누락",
             table(["경로", "ID A", "ID B"], [[name, x, y] for name, score in
                   [("Track 1", clean), ("E2E", two["e2e"]), ("판별기 단독", two["classifier"])]
                   for x, y in score["missing_judgments"]] or [["없음", "—", "—"]]),
             "## 5. 실행 시간과 모델별 비용",
             f"실행 {results['elapsed_sec']:.2f}초 · 예상 {won(results['estimated_krw'])} · "
             f"실측 사용량 환산 합계 {won(results['actual_cost_krw'])}",
             table(["모델", "API 호출", "캐시 적중", "입력", "출력", "사고", "비용"],
                   [[model, *(row[k] for k in FIELDS), won(row["actual_cost_krw"])]
                    for model, row in results["usage_by_model"].items()]),
             "환율은 달러당 1,400원이며 사고 토큰에는 출력 단가를 적용했다. 임베딩은 100만 토큰당 $0.15로 가정했다."]
    if results["actual_cost_krw"] is None:
        lines.append(f"일부 응답의 사용량이 없어 전체 금액을 확정할 수 없다. 확인된 모델 소계는 {won(results['measured_subtotal_krw'])}이다.")
    baseline = HERE / "external_holdout_before_metrics.json"
    if baseline.is_file():
        lines.extend(priority_comparison(read_json(baseline), results))
    return "\n\n".join(lines) + "\n"


def fraction(row, numerator, denominator):
    n, d = row[numerator], row[denominator]
    return f"{n}/{d}", percent(ratio(n, d))


def alert_table(alerts):
    return table(["ID A", "ID B", "심각도", "판정 근거"],
                 [[r["id_a"], r["id_b"], r.get("severity", "—"), r.get("summary") or r.get("reasoning", "—")]
                  for r in alerts] or [["없음", "—", "—", "—"]])


def run(v1, v2, overlay, quick, labels, params, pos, neg, cost):
    from src import llm_client
    from src.consistency_checker import check_consistency, generate_candidate_pairs
    from src.diff_analyzer import analyze_diff
    from src.rag_store import HybridRAGStore
    from src.spec_generator import generate_specs_and_rtm
    from src.validator import validate_pipeline_outputs

    started = perf_counter()
    client = GuardedClient(llm_client.GeminiClient(
        model=FLASH, cache_dir=HERE.parent / "data" / "cache", use_cache=True))
    pool = v2 + overlay
    def evaluate(cards, limit, forced=None):
        if forced is None:
            rag = HybridRAGStore(cards, llm_client=client, use_embeddings=True)
            pairs = generate_candidate_pairs(cards, rag, max_pairs=limit)
        else:
            lookup = index(cards)
            pairs = [(lookup[x], lookup[y]) for x, y in sorted(forced)]
        tested = {tuple(sorted((x["req_id"], y["req_id"]))) for x, y in pairs}
        require(0 < len(tested) == len(pairs) <= limit, "Candidate count")
        result = check_consistency(cards, client, candidate_pairs=pairs, batch_size=4, model_override=A)
        return result, score_a(result, tested, pos, neg)

    pure, clean = evaluate(v2, LIMITS[0])
    pure["conflicts"] = clean["alerts"]
    pure["conflicts_count"] = len(clean["alerts"])
    e2e = evaluate(pool, LIMITS[1])[1]
    isolated = evaluate(pool, LIMITS[2], pos | neg)[1]
    diff = analyze_diff(v1, v2, [], client, batch_size=8, model_override=FLASH)
    predicted = {i: row["status"] for i, row in index(diff["diff_items"]).items()}
    require(predicted.keys() == labels.keys(), "Incomplete diff")
    errors = {i: [labels[i], predicted[i]] for i in labels if labels[i] != predicted[i]}
    matrix = {k: Counter(predicted[i] for i in labels if labels[i] == k) for k in sorted(set(labels.values()))}
    # Rank predicted changes only, never reference labels.
    targets = sorted((c for c in v2 if predicted[c["req_id"]] in {"ADDED", "MODIFIED"}),
                     key=lambda c: c["req_id"])[:MAX_ITEMS]
    ids = list(index(targets))
    specs = generate_specs_and_rtm(targets, client, critical_crs_ids=set(pure["critical_crs_ids"]),
                                  major_crs_ids=set(pure["major_crs_ids"]), batch_size=5,
                                  max_items=MAX_ITEMS, model_override=FLASH)
    validation = validate_pipeline_outputs(v2, ids, specs, pure)
    missing = {}
    for rid in sorted(params.keys() & set(ids)):
        text = " ".join(str(row.get(field, "")) for k in ("syrs", "srs", "syrts", "srts")
                        for row in specs[k] if row.get("parent_crs_id") == rid
                        for field in ("description", "input_condition", "expected_result"))
        missing[rid] = [term for term in params[rid] if term.lower() not in text.lower()]
    term_count = sum(len(params[rid]) for rid in missing)
    terms = dict(total=term_count, preserved=term_count - sum(map(len, missing.values())))
    fpr = ratio(sum(r["is_conflict"] for r in clean["judgments"]), clean["judged_count"])
    accuracy = 1 - len(errors)/len(labels)
    results = dict(parser_history=HISTORY, estimated_krw=cost, elapsed_sec=perf_counter()-started,
                   **client.accounting(),
                   track1=dict(scope="100% AUTOSAR", quick=quick, a_fpr=fpr, a=pure, a_score=clean,
                               technical_terms=terms,
                               b_accuracy=accuracy, confusion=matrix, errors=errors, b=diff,
                               c_targets=ids, c_summary=specs["summary"], validation=validation,
                               missing_terms=missing, untested_terms=sorted(params.keys()-set(ids))),
                   track2=dict(scope="314 AUTOSAR + 12 OEM", e2e=e2e, classifier=isolated))
    (HERE / "external_holdout_metrics.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "external_holdout_report.md").write_text(report_md(results), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-over-budget", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    data = load_inputs()
    v1, v2, overlay, q, labels, params, pos, neg = data
    print(HISTORY)
    print(f"Track 1 PDF {len(v1)} → {len(v2)} | Track 2 PDF {len(v2)} + OEM {len(overlay)} = {len(v2+overlay)}")
    print(f"ID PASS {len(labels)} labels {dict(Counter(labels.values()))}, parameters {len(params)}, "
          f"positive {len(pos)}, hard negative {len(neg)}")
    print(f"Hash skip {q['unchanged_exact']}/{len(v2)} ({q['llm_skip_ratio_pct']}%), "
          f"candidates {q['modified_candidates']}, added {q['added']}, deleted {q['deleted']}")
    cost = plan(v2, v2 + overlay, q)
    if cost > 500 and not args.allow_over_budget:
        raise SystemExit("Estimated cost exceeds ₩500. Stopped before API initialization.")
    if args.dry_run:
        print("DRY RUN | actual API calls 0 | actual cost ₩0")
        return
    run(*data, cost)


if __name__ == "__main__":
    main()
