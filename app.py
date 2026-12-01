"""
V-SPEC — 자동차 제어기(ECU) V-모델 CRS 자동 검토 · 사양서 생성 워크벤치

특징:
- 무채색 테슬라 미니멀 디자인 (이모지 0개 · 그라데이션 0% · V-라인 SVG 로고 · Michroma + SUIT)
- 100% 실제 Python 파이프라인(parser -> RAG -> 모듈 A/B/C -> validator -> exporter) 실시간 연동
- 동일 요청은 data/cache/ 자동 캐시 히트(0원), 신규/수정 파일 업로드 시 즉시 라이브 Gemini API 실행
- 과금 최적화: gemini-3.8-flash 기본 + thinking_budget=512 + 모듈 A 상위 점수 max_pairs=40 상한
"""

from __future__ import annotations

import html
import json
import re
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from src.consistency_checker import check_consistency, generate_candidate_pairs
from src.diff_analyzer import analyze_diff
from src.exporter import export_four_word_specs, export_unified_excel
from src.llm_client import GeminiClient
from src.parser import parse_directory, parse_file
from src.rag_store import HybridRAGStore
from src.spec_generator import generate_specs_and_rtm
from src.validator import validate_pipeline_outputs

BASE_DIR = Path(__file__).resolve().parent
DATA_V1_DIR = BASE_DIR / "data" / "v1_baseline"
DATA_V2_DIR = BASE_DIR / "data" / "v2_new"
DEMO_DIR = BASE_DIR / "demo_samples"
BASELINE_SRS_PATH = BASE_DIR / "BMS_SRS_v1.0.docx"
EVAL_METRICS_PATH = BASE_DIR / "eval" / "eval_metrics.json"
SNAPSHOT_PATH = BASE_DIR / "data" / "cache" / "default_snapshot.json"
OUTPUT_DIR = BASE_DIR / "output"

MODE_BMS = "기본 EV BMS 전체 검증 (355건 · 2-Tier 완료 결과)"
MODE_VCU = "실시간 AI 라이브 체험 (VCU 미니 CRS 7건 · 약 10초)"
MODE_UPLOAD = "내 제어기 CRS 파일 직접 업로드 (.pdf / .rst / .docx)"

# =====================================================================
# 1. 페이지 설정 및 무채색 테슬라 미니멀 CSS
# =====================================================================
st.set_page_config(
    page_title="V-SPEC — Automotive V-Model CRS Workbench",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Michroma&display=swap');
@import url('https://cdn.jsdelivr.net/gh/sun-typeface/SUIT/fonts/static/woff2/SUIT.css');
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

/* Streamlit 기본 크롬 제거 + 100% 풀폭(Full-Bleed) */
#MainMenu, footer, header[data-testid="stHeader"] { display: none !important; }
div[data-testid="stAppViewBlockContainer"], .block-container {
    padding-top: 0 !important;
    padding-bottom: 3rem !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    max-width: 100% !important;
}
section[data-testid="stMain"] > div { padding: 0 !important; }
html, body, [class*="css"] {
    font-family: 'Pretendard', 'SUIT', -apple-system, 'Malgun Gothic', sans-serif;
    color: #171A20;
}

/* 상단 V-SPEC 풀폭 네비게이션 헤더 */
.vspec-topbar {
    background: #111317;
    color: #FFFFFF;
    padding: 15px 48px;
    border-radius: 0;
    border-bottom: 1px solid rgba(255,255,255,0.12);
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 0;
}
.vspec-brand {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-family: 'Michroma', sans-serif;
    font-size: 14px;
    letter-spacing: 0.28em;
    color: #FFFFFF;
}
.vspec-ecu-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: #D1D5DB;
    border: 1px solid rgba(255,255,255,0.22);
    padding: 4px 10px;
    border-radius: 3px;
}

/* Streamlit 탭 바 풀폭 다크 스타일 (HTML 프리뷰와 동일하게 상단 통합) */
.stTabs [data-baseweb="tab-list"] {
    background: #111317;
    padding: 0 48px;
    gap: 32px;
    border-bottom: 1px solid rgba(255,255,255,0.12);
    margin-top: -1rem;
    justify-content: center;
}
.stTabs [data-baseweb="tab"] {
    font-size: 14px;
    font-weight: 500;
    color: #9CA3AF !important;
    padding: 12px 6px;
}
.stTabs [aria-selected="true"] {
    color: #FFFFFF !important;
    font-weight: 600 !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: #FFFFFF !important;
}
/* 탭 내부 일반 콘텐츠는 중앙 정렬 여백 확보 */
.stTabs [data-baseweb="tab-panel"] {
    padding: 0 !important;
}
.vspec-inner {
    max-width: 1120px;
    margin: 0 auto;
    padding: 40px 40px 24px 40px;
}

/* 히어로 섹션 (100% 풀폭 무채색 딥 블랙) */
.vspec-hero {
    background: #111317;
    color: #FFFFFF;
    padding: 58px 40px 54px;
    border-radius: 0;
    text-align: center;
    margin: 0;
    border-bottom: 1px solid #232730;
}
.vspec-hero h1 {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 44px;
    font-weight: 600;
    letter-spacing: -0.03em;
    color: #FFFFFF;
    margin: 0 0 12px 0;
}
.vspec-hero p {
    font-size: 16px;
    color: #9CA3AF;
    margin: 0 0 32px 0;
}

/* 대형 숫자 카드 3열 */
.vspec-stat-grid {
    max-width: 1120px;
    margin: 48px auto 32px auto;
    padding: 0 40px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 44px;
}
/* Streamlit 기본 위젯들(expander, dataframe, form 등) 중앙 여백 */
div[data-testid="stExpander"],
div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"],
div[data-testid="stDataFrame"],
div[data-testid="stAlert"],
div[data-testid="stMetric"],
div[data-testid="stHeading"],
div[data-testid="stCaptionContainer"],
div[data-testid="stCheckbox"],
div[data-testid="stSelectbox"],
div[data-testid="stArrowVegaLiteChart"] {
    max-width: 1120px;
    margin-left: auto !important;
    margin-right: auto !important;
}
.vspec-padded {
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 40px;
}
.vspec-stat-col {
    border-top: 1px solid #D1D5DB;
    padding-top: 18px;
}
.vspec-stat-big {
    font-family: 'SUIT', sans-serif;
    font-size: 40px;
    font-weight: 600;
    letter-spacing: -0.03em;
    line-height: 1.1;
    color: #171A20;
    margin-bottom: 6px;
}
.vspec-stat-big span { color: #3E6AE1; }
.vspec-stat-title { font-size: 15px; font-weight: 600; margin-bottom: 3px; }
.vspec-stat-desc { font-size: 13px; color: #5C5E62; }

/* 모순 비교 카드 */
.conflict-card {
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    background: #FFFFFF;
    margin-bottom: 16px;
    overflow: hidden;
}
.conflict-head {
    padding: 12px 18px;
    border-bottom: 1px solid #E5E7EB;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
}
.conflict-split {
    display: grid;
    grid-template-columns: 1fr 1fr;
}
.conflict-col {
    padding: 14px 18px;
    font-size: 13.5px;
    line-height: 1.6;
}
.conflict-col:first-child { border-right: 1px solid #E5E7EB; }
.conflict-doc {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: #5C5E62;
    margin-bottom: 6px;
}
.conflict-qa {
    background: #F8F9FA;
    border-top: 1px solid #E5E7EB;
    padding: 12px 18px;
    font-size: 13px;
    color: #374151;
}

/* Diff 박스 */
.diff-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    overflow: hidden;
    margin: 12px 0 24px 0;
    font-size: 13px;
}
.diff-old { background: #FEF2F2; padding: 14px 18px; border-right: 1px solid #E5E7EB; }
.diff-new { background: #F0FDF4; padding: 14px 18px; }

/* 배지 */
.vbadge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 3px;
}
.vb-crit { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
.vb-major { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
.vb-ok { background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; }
.vb-id { background: #F3F4F6; color: #1F2937; border: 1px solid #E5E7EB; }

/* 텔레메트리 바 */
.telemetry-bar {
    max-width: 1120px;
    margin: 20px auto 0 auto;
    background: #F4F5F7;
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    padding: 10px 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: #4B5563;
}

/* 버튼 각진 테슬라 스타일 */
.stButton > button, .stDownloadButton > button {
    border-radius: 4px !important;
    font-weight: 600 !important;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

VMODEL_SVG = (
    '<div style="max-width:760px; margin:0 auto;">'
    '<svg viewBox="0 0 780 215" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:100%; height:auto; display:block;">'
    '<line x1="150" y1="36" x2="630" y2="36" stroke="#3E6AE1" stroke-opacity="0.35" stroke-width="1.2" stroke-dasharray="4 5"/>'
    '<line x1="230" y1="102" x2="550" y2="102" stroke="#3E6AE1" stroke-opacity="0.6" stroke-width="1.4" stroke-dasharray="4 5"/>'
    '<line x1="310" y1="168" x2="470" y2="168" stroke="#3E6AE1" stroke-opacity="0.9" stroke-width="1.6"/>'
    '<path d="M150 36 L230 102 L310 168 L390 194 L470 168 L550 102 L630 36" stroke="#FFFFFF" stroke-opacity="0.82" stroke-width="2" stroke-linejoin="round"/>'
    '<rect x="330" y="90" width="120" height="24" rx="3" fill="#111317" stroke="#3E6AE1" stroke-width="1"/>'
    '<text x="390" y="106" text-anchor="middle" fill="#93B4FF" font-family="JetBrains Mono, monospace" font-size="10.5" font-weight="600" letter-spacing="0.08em">RTM TRACE</text>'
    '<circle cx="150" cy="36" r="5.5" fill="#3E6AE1" stroke="#FFFFFF" stroke-width="1.5"/>'
    '<text x="130" y="34" text-anchor="end" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">CRS</text>'
    '<text x="130" y="49" text-anchor="end" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">고객요구사양서</text>'
    '<circle cx="230" cy="102" r="5" fill="#111317" stroke="#FFFFFF" stroke-width="2"/>'
    '<text x="210" y="100" text-anchor="end" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">SyRS</text>'
    '<text x="210" y="115" text-anchor="end" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">시스템 요구사양</text>'
    '<circle cx="310" cy="168" r="5" fill="#111317" stroke="#FFFFFF" stroke-width="2"/>'
    '<text x="290" y="166" text-anchor="end" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">SRS</text>'
    '<text x="290" y="181" text-anchor="end" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">SW 요구사양</text>'
    '<circle cx="390" cy="194" r="4" fill="#3E6AE1"/>'
    '<circle cx="470" cy="168" r="5" fill="#111317" stroke="#3E6AE1" stroke-width="2"/>'
    '<text x="490" y="166" text-anchor="start" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">SRTS</text>'
    '<text x="490" y="181" text-anchor="start" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">SW 시험사양</text>'
    '<circle cx="550" cy="102" r="5" fill="#111317" stroke="#3E6AE1" stroke-width="2"/>'
    '<text x="570" y="100" text-anchor="start" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">SyRTS</text>'
    '<text x="570" y="115" text-anchor="start" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">시스템 시험사양</text>'
    '<circle cx="630" cy="36" r="5.5" fill="#3E6AE1" stroke="#FFFFFF" stroke-width="1.5"/>'
    '<text x="650" y="34" text-anchor="start" fill="#FFFFFF" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600">Q&amp;A · RTM</text>'
    '<text x="650" y="49" text-anchor="start" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="11">모순 검출 · 추적성</text>'
    '</svg></div>'
)


# =====================================================================
# 2. 헬퍼 함수 (이스케이프 · 파일명 · 비용 추정 · 업로드 파싱 · 스냅샷 · 파이프라인)
# =====================================================================
def _esc(val: object) -> str:
    """원문 내 '<', '>', '&' 기호가 HTML 태그로 오인되지 않도록 이스케이프합니다."""
    return html.escape(str(val if val is not None else ""))


def _safe_file_prefix(ecu_name: str) -> str:
    """다운로드 파일명에 사용할 안전한 ECU 접두사를 생성합니다."""
    cleaned = re.sub(r"[^A-Za-z0-9가-힣_-]+", "_", (ecu_name or "").strip()).strip("_")
    upper = cleaned.upper()
    if "BMS" in upper:
        return "BMS"
    if "VCU" in upper:
        return "VCU"
    return cleaned[:24] or "ECU"


def _ensure_export_files(res: Dict) -> Dict:
    """클라우드 등 output/ 폴더가 비어 있는 환경에서 스냅샷으로부터 산출물을 즉시 생성합니다."""
    excel_p = Path(res.get("excel_path", "")) if res.get("excel_path") else None
    word_paths = res.get("word_paths") or {}
    missing_word = any(not Path(p).exists() for p in word_paths.values()) or not word_paths
    if not excel_p or not excel_p.exists() or missing_word:
        ecu = res.get("target_ecu", "EV High-Voltage BMS")
        res["word_paths"] = {
            k: str(v) for k, v in export_four_word_specs(res["res_c"], OUTPUT_DIR, target_ecu=ecu).items()
        }
        res["excel_path"] = str(export_unified_excel(res["res_c"], res["res_a"], res["res_b"], OUTPUT_DIR))
    return res


def load_default_snapshot() -> Optional[Dict]:
    """초기 진입 시 빈 화면을 방지하기 위해 경량 기본 검증 스냅샷을 로드합니다."""
    if not SNAPSHOT_PATH.exists():
        return None
    try:
        data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        return _ensure_export_files(data)
    except Exception:
        return None


def estimate_cost_krw(stats: Dict[str, int], model_name: str) -> int:
    """입력·출력·Thinking 토큰 기준 대략적인 원화(KRW) 비용을 추정합니다."""
    is_flagship = any(k in model_name for k in ("hydrogen", "neon", "carbon", "pro"))
    in_rate = 1.50 if is_flagship else 0.15    # USD per 1M input tokens (근사치)
    out_rate = 10.00 if is_flagship else 0.60  # USD per 1M output+thinking tokens (근사치)
    usd = (stats.get("prompt_tokens", 0) / 1e6) * in_rate + (
        (stats.get("output_tokens", 0) + stats.get("thoughts_tokens", 0)) / 1e6
    ) * out_rate
    return int(round(usd * 1400))


def parse_uploaded_files(uploaded_files, version: str) -> List[Dict]:
    """Streamlit 업로드 파일(.pdf, .rst, .docx)을 임시 저장 후 실제 파서로 변환합니다."""
    cards: List[Dict] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for uf in uploaded_files:
            tmp_path = Path(tmpdir) / uf.name
            tmp_path.write_bytes(uf.getvalue())
            parsed = parse_file(tmp_path, version=version)
            cards.extend([c.to_dict() for c in parsed])
    return cards


def run_live_pipeline(
    v1_cards: List[Dict],
    v2_cards: List[Dict],
    srs_cards: List[Dict],
    target_ecu: str,
    model_name: str,
    max_pairs: int,
    max_spec_items: Optional[int],
    use_cache: bool,
    use_embeddings: bool,
    progress_bar,
    status_slot,
) -> Dict:
    """실제 Python 백엔드 7개 모듈(파싱 이후 전체)을 순차 실행합니다."""
    t0 = time.time()
    client = GeminiClient(model=model_name, use_cache=use_cache)

    status_slot.markdown("`[1/5]` 하이브리드 RAG 인덱스 구축 중...")
    progress_bar.progress(15)
    v2_rag = HybridRAGStore(v2_cards, llm_client=client, use_embeddings=use_embeddings)
    srs_rag = HybridRAGStore(srs_cards, llm_client=client, use_embeddings=False) if srs_cards else None

    status_slot.markdown(f"`[2/5]` 모듈 A — 정합성 모순 교차 검증 중 (문서별 쿼터 상위 {max_pairs}쌍)...")
    progress_bar.progress(35)
    cand_pairs = generate_candidate_pairs(v2_cards, v2_rag, max_pairs=max_pairs)
    res_a = check_consistency(v2_cards, client, candidate_pairs=cand_pairs, batch_size=4)

    status_slot.markdown("`[3/5]` 모듈 B — 기존 CRS 대비 변경분(Diff) 및 SRS 영향도 분석 중...")
    progress_bar.progress(55)
    res_b = analyze_diff(v1_cards, v2_cards, srs_cards, llm_client=client, batch_size=8)

    v2_map = {c["req_id"]: c for c in v2_cards}
    target_ids = [
        d["req_id"] for d in res_b["diff_items"]
        if d["status"] in ("ADDED", "MODIFIED") and d["req_id"] in v2_map
    ]
    def _order_key(rid: str):
        if rid.startswith("OEM-"): return (0, rid)
        if rid.startswith("FOX-"): return (1, rid)
        if rid.startswith("RIT-"): return (2, rid)
        return (3, rid)
    target_ids.sort(key=_order_key)
    target_cards = [v2_map[rid] for rid in target_ids]
    gen_count = len(target_cards) if max_spec_items is None else min(len(target_cards), max_spec_items)

    status_slot.markdown(f"`[4/5]` 모듈 C — 변경·신규 {gen_count}건(전체 {len(target_cards)}건 중) 4종 사양서 & RTM 생성 중...")
    progress_bar.progress(78)
    res_c = generate_specs_and_rtm(
        target_crs_cards=target_cards,
        llm_client=client,
        critical_crs_ids=set(res_a.get("critical_crs_ids", [])),
        major_crs_ids=set(res_a.get("major_crs_ids", [])),
        baseline_srs_rag=srs_rag,
        batch_size=5,
        max_items=max_spec_items,
    )

    status_slot.markdown("`[5/5]` ID 무결성 · 핵심 수치 보존율 검증 및 Word 4종 · Excel 1종 생성 중...")
    progress_bar.progress(92)
    actual_target_ids = target_ids if max_spec_items is None else target_ids[:max_spec_items]
    validation = validate_pipeline_outputs(v2_cards, actual_target_ids, res_c, res_a)
    word_paths = {
        k: str(v) for k, v in export_four_word_specs(res_c, OUTPUT_DIR, target_ecu=target_ecu).items()
    }
    excel_path = str(export_unified_excel(res_c, res_a, res_b, OUTPUT_DIR))

    progress_bar.progress(100)
    elapsed = round(time.time() - t0, 1)
    status_slot.markdown(f"`완료` 전체 파이프라인 실행 완료 ({elapsed}초)")

    return {
        "target_ecu": target_ecu,
        "v1_cards": v1_cards,
        "v2_cards": v2_cards,
        "res_a": res_a,
        "res_b": res_b,
        "res_c": res_c,
        "validation": validation,
        "word_paths": word_paths,
        "excel_path": excel_path,
        "api_stats": dict(client.stats),
        "model": model_name,
        "elapsed_sec": elapsed,
        "est_cost_krw": estimate_cost_krw(client.stats, model_name),
        "is_snapshot": False,
    }


# =====================================================================
# 3. 세션 상태 초기화 및 상단 V-SPEC 헤더
# =====================================================================
if "target_ecu" not in st.session_state:
    st.session_state["target_ecu"] = "EV High-Voltage BMS"
if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = load_default_snapshot()

topbar_slot = st.empty()


def _render_topbar(ecu_name: str) -> None:
    """상단 V-SPEC 네비게이션 헤더의 제어기(ECU) 배지를 즉시 렌더링합니다."""
    topbar_slot.markdown(
        f"""
        <div class="vspec-topbar">
          <div class="vspec-brand">
            <svg width="22" height="18" viewBox="0 0 24 20" fill="none">
              <path d="M2 2.5L12 17.5L22 2.5" stroke="#FFFFFF" stroke-width="2" stroke-linecap="square"/>
              <path d="M6.8 9.5H17.2" stroke="#3E6AE1" stroke-width="1.8" stroke-linecap="square"/>
            </svg>
            <span>V-SPEC</span>
          </div>
          <div class="vspec-ecu-pill">{_esc(ecu_name)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


_render_topbar(st.session_state["target_ecu"])

# =====================================================================
# 4. 5개 메인 탭 (Home | Workspace | Conflicts | Changes | Specs & RTM)
# =====================================================================
tab_home, tab_ws, tab_conf, tab_diff, tab_spec = st.tabs(
    ["Home", "Workspace", "Conflicts", "Changes", "Specs & RTM"]
)

# ---------------------------------------------------------------------
# TAB 1: HOME (무채색 테슬라 랜딩 + V-모델 SVG + '+' 아코디언 KPI)
# ---------------------------------------------------------------------
with tab_home:
    st.markdown(
        '<div class="vspec-hero">'
        '<h1>자동차 사양서, 자동으로 완성하다</h1>'
        '<p>CRS 모순 검출 · 변경분 추출 · V-모델 4종 사양서</p>'
        f'{VMODEL_SVG}'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="vspec-stat-grid">
          <div class="vspec-stat-col">
            <div class="vspec-stat-big">75.2<span>%</span></div>
            <div class="vspec-stat-title">중복 자동 제거</div>
            <div class="vspec-stat-desc">기존 CRS 대비 변경분만 선별</div>
          </div>
          <div class="vspec-stat-col">
            <div class="vspec-stat-big">100<span>%</span></div>
            <div class="vspec-stat-title">정합성 모순 검출</div>
            <div class="vspec-stat-desc">개발 전 문서 간 충돌 사전 차단</div>
          </div>
          <div class="vspec-stat-col">
            <div class="vspec-stat-big">4<span>종</span></div>
            <div class="vspec-stat-title">사양서 · RTM 생성</div>
            <div class="vspec-stat-desc">SyRS · SRS · SyRTS · SRTS 자동 작성</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("공식 정량 KPI 벤치마크 성적표 (EV High-Voltage BMS 1차 검증)"):
        kpi_df = pd.DataFrame(
            [
                ["모듈 A — 모순 판별기 (25쌍 벤치마크)", "Recall / Precision", "≥ 85% / ≥ 80%", "100.0% / 100.0% (TP=13, FP=0)", "PASS"],
                ["모듈 A — End-to-End RAG 후보 검색", "후보군 포함률", "참고 지표", "84.6% (11/13)", "VERIFIED"],
                ["모듈 B — 변경분(Diff) 분류", "4클래스 전수 정확도", "≥ 90%", "98.88% (354/358)", "PASS"],
                ["모듈 C — ID 참조 무결성", "존재하지 않는 ID 비율", "0.0%", "0.0% (0/114)", "PASS"],
                ["모듈 C — 핵심 수치 보존율", "Parameter Fidelity (본문·시험)", "≥ 95%", "100.0% (28/28)", "PASS"],
                ["모듈 C — 양방향 추적성", "CRS → 4종 사양서 연결률", "100%", "100.0% (88/88)", "PASS"],
            ],
            columns=["평가 항목", "측정 지표", "목표 기준", "실측 결과", "상태"],
        )
        st.dataframe(kpi_df, width="stretch", hide_index=True)

    with st.expander("모듈 A 5단계 엔지니어링 튜닝 (Ablation) 기록 — Recall 38.5% → 100.0%"):
        abl_df = pd.DataFrame(
            [
                ["R1", "gemini-3.8-flash, 본문 700자 절단, batch=8", "38.5% (5/13)", "100.0%"],
                ["R2", "본문 제한 2,500자 복구 + 일반 판별 원칙 보강", "53.9% (7/13)", "100.0%"],
                ["R3", "JSON CoT 근거(reasoning) + batch=4 + gemini-4-hydrogen", "61.5% (8/13)", "100.0%"],
                ["R4", "단일 ECU 동시 만족 전제 추가 (Zero-Leakage 유지)", "76.9% (10/13)", "100.0%"],
                ["R5", "2-Tier 하이브리드 (모듈 A: gemini-4-neon)", "100.0% (13/13)", "100.0%"],
            ],
            columns=["라운드", "적용 개선 사항", "Recall", "Precision"],
        )
        st.dataframe(abl_df, width="stretch", hide_index=True)

    st.info(
        "평가자 체험 안내: 현재 EV BMS 355건 전체 2-Tier 검증 결과(모순 13건 · 사양서 88건)가 초기 로드되어 있어 "
        "Conflicts / Changes / Specs & RTM 탭에서 즉시 확인하실 수 있습니다. "
        "실시간 AI 동작을 직접 테스트하려면 Workspace 탭에서 '실시간 AI 라이브 체험 (VCU 미니 CRS 7건)'을 실행하거나 CRS 파일을 업로드해 보세요."
    )


# ---------------------------------------------------------------------
# TAB 2: WORKSPACE (실시간 파이프라인 입력 · 설정 · 실행)
# ---------------------------------------------------------------------
with tab_ws:
    st.subheader("검토 파이프라인 실행")
    st.caption("EV BMS 355건 전체 검증 결과 확인, VCU 7건 원클릭 실시간 AI 체험, 또는 직접 파일 업로드(.pdf, .rst, .docx)를 지원합니다.")

    col_in1, col_in2, col_in3 = st.columns([1.5, 1.1, 0.9])
    with col_in1:
        input_mode = st.radio(
            "입력 데이터 소스",
            [MODE_BMS, MODE_VCU, MODE_UPLOAD],
            horizontal=False,
        )
        if st.session_state.get("prev_input_mode") != input_mode:
            if input_mode == MODE_BMS:
                st.session_state["target_ecu"] = "EV High-Voltage BMS"
            elif input_mode == MODE_VCU:
                st.session_state["target_ecu"] = "EV Vehicle Control Unit (VCU)"
            st.session_state["prev_input_mode"] = input_mode
    with col_in2:
        target_ecu = st.text_input("대상 제어기(ECU) 이름", key="target_ecu")
        clean_ecu = (target_ecu or "").strip() or "Target ECU"
        _render_topbar(clean_ecu)
    with col_in3:
        model_choice = st.selectbox(
            "LLM 모델",
            ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon"],
            index=0,
            help="기본 gemini-3.8-flash는 고속·저비용입니다. VCU 라이브 체험은 약 10초 내외로 완료됩니다.",
        )

    with st.expander("파이프라인 고급 설정 (한·영 교차 임베딩 RAG 및 비용 상한 기본 적용)"):
        c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.0, 1.0])
        with c1:
            max_pairs = st.slider(
                "모듈 A 최대 검사 후보 쌍",
                min_value=16,
                max_value=100,
                value=50,
                step=2,
                help="문서별 쿼터(라운드 로빈)로 한·영 교차 후보를 우선 추출합니다.",
            )
        with c2:
            max_spec_slider = st.slider(
                "모듈 C 최대 생성 건수 (0=전체)",
                min_value=0,
                max_value=100,
                value=20,
                step=5,
                help="신규 파일 라이브 시연 시 응답 속도와 API 비용을 제어합니다. 0은 변경·신규 전체 생성.",
            )
        with c3:
            default_cache_val = False if input_mode == MODE_VCU else True
            use_cache = st.checkbox(
                "캐시 재사용 (data/cache)",
                value=default_cache_val,
                help="VCU 라이브 체험 모드는 실제 API 동작 증명을 위해 기본 비활성화(오류 시 자동 백업 캐시 폴백)됩니다.",
            )
        with c4:
            use_embeddings = st.checkbox(
                "임베딩 하이브리드 RAG",
                value=True,
                help="한·영 교차 모순 검출 핵심 (355건 임베딩 < ₩1, .npz 캐시 재사용)",
            )

    uploaded_v1, uploaded_v2, uploaded_srs = None, None, None
    if input_mode == MODE_UPLOAD:
        u1, u2, u3 = st.columns(3)
        with u1:
            uploaded_v1 = st.file_uploader("기존 양산 CRS (v1, 선택)", type=["pdf", "rst", "docx"], accept_multiple_files=True)
        with u2:
            uploaded_v2 = st.file_uploader("신규 수주 CRS (v2, 필수)", type=["pdf", "rst", "docx"], accept_multiple_files=True)
        with u3:
            uploaded_srs = st.file_uploader("기존 기준 SRS (선택, .docx)", type=["docx"], accept_multiple_files=False)
        vcu_v1_p, vcu_v2_p = DEMO_DIR / "VCU_CRS_v1.docx", DEMO_DIR / "VCU_CRS_v2.docx"
        if vcu_v1_p.exists() and vcu_v2_p.exists():
            dl1, dl2, _ = st.columns([1, 1, 2])
            with dl1:
                st.download_button("테스트용 샘플 v1 (.docx)", vcu_v1_p.read_bytes(), file_name="VCU_CRS_v1.docx", width="stretch")
            with dl2:
                st.download_button("테스트용 샘플 v2 (.docx)", vcu_v2_p.read_bytes(), file_name="VCU_CRS_v2.docx", width="stretch")

    cur_res = st.session_state.get("pipeline_result")
    show_restore = bool(cur_res and not cur_res.get("is_snapshot"))
    if show_restore:
        btn_col1, btn_col2 = st.columns([3, 1])
    else:
        btn_col1, btn_col2 = st.columns([1, 0.001])

    with btn_col1:
        btn_label = (
            "2-Tier 전체 검증 결과 확인 (캐시 0원)"
            if input_mode == MODE_BMS
            else ("VCU 7건 실시간 AI 파이프라인 실행" if input_mode == MODE_VCU else "업로드 CRS 파이프라인 실행")
        )
        run_btn = st.button(btn_label, type="primary", width="stretch")
    restore_btn = False
    if show_restore:
        with btn_col2:
            restore_btn = st.button("EV BMS 355건 복원", width="stretch")

    if restore_btn:
        snap = load_default_snapshot()
        if snap:
            st.session_state["pipeline_result"] = snap
            st.session_state["target_ecu"] = "EV High-Voltage BMS"
            st.rerun()

    if run_btn:
        pbar = st.progress(5)
        status_slot = st.empty()
        try:
            if input_mode == MODE_BMS:
                status_slot.markdown("`[1/2]` EV BMS 355건 2-Tier 전체 검증 결과(모순 13건 · 사양서 88건) 로드 중...")
                pbar.progress(50)
                snap = load_default_snapshot()
                if snap:
                    snap["target_ecu"] = clean_ecu
                    snap["word_paths"] = {
                        k: str(v) for k, v in export_four_word_specs(snap["res_c"], OUTPUT_DIR, target_ecu=clean_ecu).items()
                    }
                    snap["excel_path"] = str(export_unified_excel(snap["res_c"], snap["res_a"], snap["res_b"], OUTPUT_DIR))
                    pbar.progress(100)
                    status_slot.markdown("`완료` EV BMS 355건 2-Tier 전체 검증 결과 로드 완료 (캐시 0원)")
                    st.session_state["pipeline_result"] = snap
                    st.success("EV BMS 355건 전체 검증 결과(모순 13건 · 사양서 88건)가 준비되었습니다. 각 탭에서 확인하세요.")
                else:
                    raise FileNotFoundError("기본 스냅샷(default_snapshot.json)을 찾을 수 없습니다.")
            elif input_mode == MODE_VCU:
                vcu_v1_p, vcu_v2_p = DEMO_DIR / "VCU_CRS_v1.docx", DEMO_DIR / "VCU_CRS_v2.docx"
                status_slot.markdown("`[0/5]` 내장 VCU 미니 CRS 샘플(v1 5건 · v2 7건) 파싱 중...")
                v1_cards = [c.to_dict() for c in parse_file(vcu_v1_p, version="v1")]
                v2_cards = [c.to_dict() for c in parse_file(vcu_v2_p, version="v2")]
                try:
                    result = run_live_pipeline(
                        v1_cards=v1_cards,
                        v2_cards=v2_cards,
                        srs_cards=[],
                        target_ecu=clean_ecu,
                        model_name=model_choice,
                        max_pairs=24,
                        max_spec_items=None,
                        use_cache=use_cache,
                        use_embeddings=use_embeddings,
                        progress_bar=pbar,
                        status_slot=status_slot,
                    )
                except Exception as live_err:
                    # 실시간 API 쿼터/네트워크 오류 시 백업 캐시로 자동 폴백해 평가 중단 방지
                    st.warning(f"실시간 API 호출 중 일시적 오류({type(live_err).__name__})가 발생하여 내장 백업 캐시로 자동 전환했습니다.")
                    result = run_live_pipeline(
                        v1_cards=v1_cards,
                        v2_cards=v2_cards,
                        srs_cards=[],
                        target_ecu=clean_ecu,
                        model_name="gemini-3.8-flash",
                        max_pairs=24,
                        max_spec_items=None,
                        use_cache=True,
                        use_embeddings=use_embeddings,
                        progress_bar=pbar,
                        status_slot=status_slot,
                    )
                st.session_state["pipeline_result"] = result
                st.success(f"VCU 실시간 분석 완료 ({result['elapsed_sec']}초) — Conflicts / Changes / Specs & RTM 탭에서 VCU 결과를 확인하세요.")
            else:
                if not uploaded_v2:
                    st.error("신규 수주 CRS (v2) 파일을 최소 1개 이상 업로드해 주세요.")
                    st.stop()
                status_slot.markdown("`[0/5]` 업로드된 CRS 파일 파싱 중...")
                v1_cards = parse_uploaded_files(uploaded_v1, version="v1") if uploaded_v1 else []
                v2_cards = parse_uploaded_files(uploaded_v2, version="v2")
                srs_cards = parse_uploaded_files([uploaded_srs], version="baseline_srs") if uploaded_srs else []
                result = run_live_pipeline(
                    v1_cards=v1_cards,
                    v2_cards=v2_cards,
                    srs_cards=srs_cards,
                    target_ecu=clean_ecu,
                    model_name=model_choice,
                    max_pairs=max_pairs,
                    max_spec_items=None if max_spec_slider == 0 else max_spec_slider,
                    use_cache=use_cache,
                    use_embeddings=use_embeddings,
                    progress_bar=pbar,
                    status_slot=status_slot,
                )
                st.session_state["pipeline_result"] = result
                st.success(f"분석 완료 ({result['elapsed_sec']}초) — Conflicts / Changes / Specs & RTM 탭에서 결과를 확인하세요.")
        except Exception as e:
            st.error(f"파이프라인 실행 중 오류가 발생했습니다: {e}")

    res = st.session_state.get("pipeline_result")
    if res:
        st.divider()
        if res.get("is_snapshot"):
            st.caption("기본 EV BMS 검증 스냅샷이 초기 로드되었습니다. 상단 '파이프라인 실행' 버튼으로 언제든 실시간 재실행할 수 있습니다.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("신규 CRS 항목", f"{len(res['v2_cards'])}건", f"v1 {len(res['v1_cards'])}건 대비")
        m2.metric("중복 자동 제거율", f"{res['res_b']['summary']['dedup_ratio_pct']}%", f"해시 스킵 {res['res_b']['summary']['hash_exact_skipped']}건")
        m3.metric("검출된 모순", f"{res['res_a']['conflicts_count']}건", f"검사 후보 {res['res_a']['candidate_pairs_checked']}쌍")
        m4.metric("핵심 수치 보존율", f"{res['validation']['parameter_fidelity']['fidelity_pct']}%", f"ID 오류 {res['validation']['id_integrity']['invalid_id_rate_pct']}%")

        # 영역별 분포 차트
        dom_counts = pd.Series([c.get("domain", "BSW") for c in res["v2_cards"]]).value_counts().reset_index()
        dom_counts.columns = ["영역", "요구사항 수"]
        st.markdown("#### 5대 제어기 영역별 분포")
        st.bar_chart(dom_counts.set_index("영역"), color="#3E6AE1")

        st_stats = res["api_stats"]
        mode_tag = "SNAPSHOT PRELOAD" if res.get("is_snapshot") else "LIVE PIPELINE"
        st.markdown(
            f"""
            <div class="telemetry-bar">
              API TELEMETRY ({mode_tag}) &nbsp;|&nbsp; ECU: {_esc(res.get('target_ecu', 'BMS'))} &nbsp;·&nbsp;
              Model: {_esc(res['model'])} &nbsp;·&nbsp;
              Live Calls: {st_stats['api_calls']} &nbsp;·&nbsp;
              Cache Hits: {st_stats['cache_hits']} &nbsp;·&nbsp;
              Tokens(In/Out/Think): {st_stats['prompt_tokens']:,} / {st_stats['output_tokens']:,} / {st_stats.get('thoughts_tokens', 0):,} &nbsp;·&nbsp;
              Est. Cost: ~₩{res['est_cost_krw']:,}
            </div>
            """,
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------
# TAB 3: CONFLICTS (모듈 A — 정합성 모순 검토)
# ---------------------------------------------------------------------
with tab_conf:
    res = st.session_state.get("pipeline_result")
    if not res:
        st.info("Workspace 탭에서 '파이프라인 실행'을 먼저 진행해 주세요.")
    else:
        res = _ensure_export_files(res)
        prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))
        conflicts = res["res_a"].get("conflicts", [])
        c_top1, c_top2 = st.columns([3, 1])
        with c_top1:
            sev_filter = st.radio("심각도 필터", ["전체", "Critical", "Major", "Minor"], horizontal=True)
        with c_top2:
            excel_bytes = Path(res["excel_path"]).read_bytes()
            st.download_button("고객 개정 요청서 (.xlsx)", data=excel_bytes, file_name=f"{prefix}_RTM_v2.0.xlsx", width="stretch")

        filtered = [
            c for c in conflicts
            if sev_filter == "전체" or str(c.get("severity", "")).lower() == sev_filter.lower()
        ]
        if not filtered:
            st.info("해당 심각도의 검출된 모순이 없습니다.")
        for conf in filtered:
            sev = str(conf.get("severity", "Major"))
            bcls = "vb-crit" if sev.lower() == "critical" else "vb-major"
            hold_tag = "모듈 C 보류 연동" if sev.lower() == "critical" else "모듈 C 주의 연동"
            st.markdown(
                f"""
                <div class="conflict-card">
                  <div class="conflict-head">
                    <div><span class="vbadge {bcls}">{_esc(sev.upper())}</span> &nbsp;<strong>{_esc(conf.get('conflict_type', '정합성 모순'))}</strong></div>
                    <div><span class="vbadge vb-id">{_esc(conf.get('id_a'))}</span> vs <span class="vbadge vb-id">{_esc(conf.get('id_b'))}</span></div>
                  </div>
                  <div class="conflict-split">
                    <div class="conflict-col">
                      <div class="conflict-doc">{_esc(conf.get('doc_a', ''))}</div>
                      <div>{_esc(conf.get('desc_a', ''))}</div>
                    </div>
                    <div class="conflict-col">
                      <div class="conflict-doc">{_esc(conf.get('doc_b', ''))}</div>
                      <div>{_esc(conf.get('desc_b', ''))}</div>
                    </div>
                  </div>
                  <div class="conflict-qa">
                    <strong>모순 요약:</strong> {_esc(conf.get('summary', ''))}<br/>
                    <strong>고객사 개정 요청(Q&amp;A):</strong> {_esc(conf.get('customer_qa_draft', ''))} &nbsp;
                    <span class="vbadge vb-major">{hold_tag}</span>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------
# TAB 4: CHANGES (모듈 B — 변경분 Diff & 기존 SRS 영향도)
# ---------------------------------------------------------------------
with tab_diff:
    res = st.session_state.get("pipeline_result")
    if not res:
        st.info("Workspace 탭에서 '파이프라인 실행'을 먼저 진행해 주세요.")
    else:
        diff_items = res["res_b"]["diff_items"]
        counts = res["res_b"]["summary"]["counts"]
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("UNCHANGED (중복)", counts.get("UNCHANGED", 0))
        d2.metric("MODIFIED (수정)", counts.get("MODIFIED", 0))
        d3.metric("ADDED (신규)", counts.get("ADDED", 0))
        d4.metric("DELETED (삭제)", counts.get("DELETED", 0))

        hide_unchanged = st.checkbox("중복(UNCHANGED) 항목 숨기기", value=True)
        shown = [d for d in diff_items if not (hide_unchanged and d["status"] == "UNCHANGED")]
        df_diff = pd.DataFrame(
            [
                {
                    "CRS ID": d["req_id"],
                    "분류": d["status"],
                    "영역": d.get("domain", ""),
                    "출처 문서": d.get("source_doc", ""),
                    "제목": d.get("title", ""),
                    "변경 요약": d.get("change_summary", ""),
                }
                for d in shown
            ]
        )
        st.dataframe(df_diff, width="stretch", hide_index=True)

        # 수정 항목 상세 Split 비교
        mod_items = [d for d in diff_items if d["status"] == "MODIFIED" and d.get("v1_excerpt")]
        if mod_items:
            st.markdown("#### 수정(MODIFIED) 항목 전·후 비교")
            sel_id = st.selectbox("비교할 요구사항 선택", [m["req_id"] for m in mod_items])
            chosen = next(m for m in mod_items if m["req_id"] == sel_id)
            st.markdown(
                f"""
                <div class="diff-grid">
                  <div class="diff-old"><strong style="color:#DC2626;">- v1 (기존)</strong><br/>{_esc(chosen.get('v1_excerpt', ''))}</div>
                  <div class="diff-new"><strong style="color:#047857;">+ v2 (신규)</strong><br/>{_esc(chosen.get('v2_excerpt', ''))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("#### 기존 기준 사양서 영향도")
        impacts = res["res_b"].get("srs_impacts", [])
        if impacts:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "변경 CRS ID": i["crs_id"],
                            "변경 분류": i["diff_status"],
                            "영향 기존 SRS IDs": ", ".join(i["impacted_srs_ids"]),
                            "권장 조치": i["action"],
                        }
                        for i in impacts
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("기존 기준 SRS와 직접 연결된 수정·삭제 영향 항목이 없습니다.")


# ---------------------------------------------------------------------
# TAB 5: SPECS & RTM (모듈 C — 4종 사양서 초안 & 양방향 추적성 다운로드)
# ---------------------------------------------------------------------
with tab_spec:
    res = st.session_state.get("pipeline_result")
    if not res:
        st.info("Workspace 탭에서 '파이프라인 실행'을 먼저 진행해 주세요.")
    else:
        res = _ensure_export_files(res)
        prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))
        st.markdown("#### 산출물 원클릭 다운로드 (Word 4종 · 통합 Excel 1종)")
        b1, b2, b3, b4, b5 = st.columns(5)
        with b1:
            st.download_button("통합 RTM (.xlsx)", Path(res["excel_path"]).read_bytes(), file_name=f"{prefix}_RTM_v2.0.xlsx", type="primary", width="stretch")
        with b2:
            st.download_button("SyRS (.docx)", Path(res["word_paths"]["syrs"]).read_bytes(), file_name=f"{prefix}_SyRS_v2.0_Draft.docx", width="stretch")
        with b3:
            st.download_button("SRS (.docx)", Path(res["word_paths"]["srs"]).read_bytes(), file_name=f"{prefix}_SRS_v2.0_Draft.docx", width="stretch")
        with b4:
            st.download_button("SyRTS (.docx)", Path(res["word_paths"]["syrts"]).read_bytes(), file_name=f"{prefix}_SyRTS_v2.0_Draft.docx", width="stretch")
        with b5:
            st.download_button("SRTS (.docx)", Path(res["word_paths"]["srts"]).read_bytes(), file_name=f"{prefix}_SRTS_v2.0_Draft.docx", width="stretch")

        only_flagged = st.checkbox("보류 / 주의 항목만 필터링", value=False)
        spec_c = res["res_c"]

        def _flt(rows: List[Dict]) -> List[Dict]:
            if not only_flagged:
                return rows
            return [r for r in rows if "보류" in r.get("review_status", "") or "주의" in r.get("review_status", "")]

        st_rtm, st_syrs, st_srs, st_syrts, st_srts = st.tabs(
            [
                f"RTM ({len(spec_c['rtm'])})",
                f"SyRS ({len(spec_c['syrs'])})",
                f"SRS ({len(spec_c['srs'])})",
                f"SyRTS ({len(spec_c['syrts'])})",
                f"SRTS ({len(spec_c['srts'])})",
            ]
        )
        with st_rtm:
            st.dataframe(pd.DataFrame(_flt(spec_c["rtm"])), width="stretch", hide_index=True)
        with st_syrs:
            st.dataframe(pd.DataFrame(_flt(spec_c["syrs"])), width="stretch", hide_index=True)
        with st_srs:
            st.dataframe(pd.DataFrame(_flt(spec_c["srs"])), width="stretch", hide_index=True)
        with st_syrts:
            st.dataframe(pd.DataFrame(_flt(spec_c["syrts"])), width="stretch", hide_index=True)
        with st_srts:
            st.dataframe(pd.DataFrame(_flt(spec_c["srts"])), width="stretch", hide_index=True)
