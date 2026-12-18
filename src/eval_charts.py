"""Tab 5 charts. Inputs are the saved evaluation and review records."""
from math import isfinite
from typing import Dict

import altair as alt


INK, BLUE, SLATE, LIGHT = "#171A20", "#3E6AE1", "#6B7280", "#CBD5E1"


def _style(chart, height=235):
    return (chart.properties(height=height, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(domain=False, ticks=False, gridColor=LIGHT, gridOpacity=0.45,
                            labelFontSize=12, labelColor=SLATE, labelPadding=8,
                            titleFontSize=12, titleColor=SLATE, titlePadding=10)
            .configure_legend(orient="bottom", title=None, labelColor=INK, labelFontSize=12,
                              labelLimit=340, symbolType="square", offset=14))


def _percent(value):
    if not isfinite(value) or not 0 <= value <= 100:
        raise ValueError("비율 범위 오류")
    return f"{value:.1f}%" if round(value, 1) == round(value, 2) else f"{value:.2f}%"


def _y():
    return alt.Y("value:Q", title=None, scale=alt.Scale(domain=[0, 112]),
                 axis=alt.Axis(values=[0, 25, 50, 75, 100], labelExpr="datum.value + '%'"))


def build_ablation_chart() -> alt.Chart:
    steps = [
        (38.5, "기본 판별 · 본문 700자"),
        (53.9, "본문 2,500자 · 일반 판별 원칙 강화"),
        (61.5, "판단 근거 추가 · 배치 4쌍"),
        (76.9, "동일 ECU에서 동시 충족 조건 명시"),
        (100.0, "2단계 검토 · 모듈 A 상위 모델 적용"),
    ]
    rows = [dict(stage=f"R{i}", improvement=note, value=value, label=_percent(value),
                 precision="100.0%") for i, (value, note) in enumerate(steps, 1)]
    base = alt.Chart(alt.Data(values=rows)).encode(
        x=alt.X("stage:N", title=None, axis=alt.Axis(labelAngle=0)), y=_y(),
        tooltip=[alt.Tooltip(f"{k}:N", title=t) for k, t in
                 [("stage", "라운드"), ("improvement", "개선 내용"),
                  ("label", "재현율"), ("precision", "정밀도")]])
    target = alt.Chart(alt.Data(values=[{"value": 85}])).encode(y=_y())
    return _style(
        target.mark_rule(color=SLATE, strokeDash=[5, 4])
        + target.mark_text(text="목표 85%", align="left", dx=4, dy=-10, color=SLATE).encode(x=alt.value(0))
        + base.mark_line(color=BLUE, strokeWidth=3, point=alt.OverlayMarkDef(filled=True, size=75))
        + base.mark_text(dy=-12, color=INK, fontWeight=600, fontSize=12).encode(text="label:N"))


def _grouped(rows, colors, tips):
    order = list(dict.fromkeys(row["series"] for row in rows))
    metrics = list(dict.fromkeys(row["metric"] for row in rows))
    for row in rows:
        row["label"] = _percent(row["value"])
    base = alt.Chart(alt.Data(values=rows)).encode(
        x=alt.X("metric:N", sort=metrics, title=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("series:N", sort=order, scale=alt.Scale(paddingInner=0.12)),
        y=_y(), tooltip=[alt.Tooltip("series:N", title="구분"), alt.Tooltip("metric:N", title="지표"),
                         alt.Tooltip("label:N", title="측정값"), *tips])
    bars = base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        color=alt.Color("series:N", title=None, scale=alt.Scale(domain=order, range=colors)))
    labels = base.mark_text(dy=-10, fontSize=12, fontWeight=600, color=INK).encode(text="label:N")
    return _style(bars + labels)


def build_holdout_before_after_chart(before: Dict, after: Dict) -> alt.Chart:
    rows = []
    for name, data in (("Before · 동결 31d0800", before), ("After · 도메인 중립", after)):
        score = data["track2"]["e2e"]
        for metric, field in (("RAG 양성 포함률", "candidate_recall"), ("E2E 재현율", "recall")):
            rows.append(dict(series=name, metric=metric, value=100 * score[field],
                             tp=score["tp"], fn=score["fn"], fp=score["fp"]))
    return _grouped(rows, [LIGHT, BLUE], [alt.Tooltip("tp:Q", title="탐지 TP"),
                                         alt.Tooltip("fn:Q", title="미탐 FN"),
                                         alt.Tooltip("fp:Q", title="오탐 FP")])


def build_cross_domain_chart(bms: Dict, obc: Dict, after: Dict) -> alt.Chart:
    metrics = ("모순 재현율", "모순 정밀도", "Diff 정확도", "추적 커버리지")
    rows = []
    for name, data, key, method in [
        ("조정 EV BMS (355건 · 판별기)", bms, "module_a", "판별기 단독"),
        ("소규모 합성 EV OBC (29건 · E2E)", obc, "module_a_e2e", "검색 포함 E2E"),
    ]:
        score = data[key]
        values = [score["recall_pct"], score["precision_pct"], data["module_b"]["accuracy_pct"],
                  data["module_c_validation"]["traceability_coverage"]["coverage_pct"]]
        rows.extend(dict(series=name, metric=k, value=v, method=method) for k, v in zip(metrics, values))
    one, end = after["track1"], after["track2"]["e2e"]
    values = [100 * end["recall"], 100 * end["precision"], 100 * one["b_accuracy"],
              one["validation"]["traceability_coverage"]["coverage_pct"]]
    for i, (metric, value) in enumerate(zip(metrics, values)):
        rows.append(dict(series="실제 외부 AUTOSAR (314/326건 · After)", metric=metric, value=value,
                         method="Track 2 · 검색 포함 E2E" if i < 2 else "Track 1 · 공식 문서"))
    return _grouped(rows, [SLATE, LIGHT, BLUE], [alt.Tooltip("method:N", title="평가 방식")])


def build_time_comparison_chart(latest_log: Dict) -> alt.Chart:
    timing, diff = latest_log["time"], latest_log["diff"]
    n = diff["reviewed_crs_count"]
    high, low = timing["manual_high_min"], timing["manual_low_min"]
    ai, human = timing["ai_gen_sec"] / 60, timing["human_review_edit_sec"] / 60
    total = ai + human
    if n <= 0 or not 0 < low <= high or not all(isfinite(v) and v >= 0 for v in (ai, human, high)):
        raise ValueError("검수 시간 범위 오류")
    basis = "문헌" if (low, high) == (20 * n, 40 * n) else "입력"
    groups = [f"수작업 {basis} 상한 ({high/n:g}분/건)", f"수작업 {basis} 하한 ({low/n:g}분/건)", "AI 활용 실측"]
    parts = ["수작업 상한", "수작업 하한", "AI 생성", "사람 검수·수정"]
    rows = []
    for i, minutes in enumerate((high, low, ai, human)):
        rows.append(dict(group=groups[min(i, 2)], part=parts[i], minutes=minutes, order=i,
                         cells=_percent(diff["cell_edit_rate_pct"]), chars=_percent(diff["char_edit_rate_pct"]),
                         reduction=f"{timing['time_reduction_low_pct']:.1f}% ~ {timing['time_reduction_high_pct']:.1f}%"))
    totals = [dict(group=groups[0], total=high, label=f"{high:.1f}분"),
              dict(group=groups[1], total=low, label=f"{low:.1f}분"),
              dict(group=groups[2], total=total, label=f"{total:.2f}분 (AI {ai:.2f} + 사람 {human:.2f})")]
    # Allow extra space when the longer breakdown is near the right edge.
    scale = alt.Scale(domain=[0, max(high * 1.18, total * 1.65)], nice=False)
    y = alt.Y("group:N", sort=groups, title=None, axis=alt.Axis(labelLimit=225, labelColor=INK))
    bars = alt.Chart(alt.Data(values=rows)).mark_bar(size=28).encode(
        y=y, x=alt.X("minutes:Q", stack="zero", title="소요 시간 (분)", scale=scale),
        order=alt.Order("order:Q", sort="ascending"),
        color=alt.Color("part:N", title=None, scale=alt.Scale(domain=parts, range=[LIGHT, SLATE, BLUE, INK])),
        tooltip=[alt.Tooltip("part:N", title="구성"), alt.Tooltip("minutes:Q", title="소요 시간(분)", format=".2f"),
                 alt.Tooltip("cells:N", title="수정 셀 비율"), alt.Tooltip("chars:N", title="문자 편집률"),
                 alt.Tooltip("reduction:N", title="기준 대비 절감률")])
    labels = alt.Chart(alt.Data(values=totals)).mark_text(
        align="left", dx=8, fontSize=12, fontWeight=600, color=INK).encode(
            y=y, x=alt.X("total:Q", scale=scale, title="소요 시간 (분)"), text="label:N")
    return _style(bars + labels, height=185)
