"""
V-SPEC — 자동차 제어기(ECU) V-모델 고객요구사양서(CRS) 자동 검토 · 사양서 작성 워크벤치

특징:
- 실무 중심 한글 UI: 접속 즉시 '사양 검토 실행' 작업 화면 배치, 홍보성 대형 수치 제거
- 5개 현업 한글 메뉴: 사양 검토 실행 | 모순 검출 · 고객 Q&A | 변경분 · 영향도 | 4종 사양서 · 추적표 | 성능 검증 · 시간 분석
- 100% 실제 Python 파이프라인(parser -> RAG -> 모듈 A/B/C -> validator -> exporter) 실시간 연동
- 인라인 사양서 편집(st.data_editor): 사람이 화면에서 직접 수정한 문구·수치·검토 상태가 Word 4종(.docx)·통합 Excel(.xlsx)에 즉시 반영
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
SNAPSHOT_PATH = BASE_DIR / "data" / "cache" / "default_snapshot.json"
OUTPUT_DIR = BASE_DIR / "output"

MODE_BMS = "기본 EV BMS 검증 세트 (355건 · 2-Tier 사전 검증 결과)"
MODE_VCU = "실시간 AI 체험 (VCU 미니 CRS 7건 · 약 10초)"
MODE_UPLOAD = "내 제어기 CRS 파일 직접 업로드 (.pdf / .rst / .docx)"

NAV_TABS = [
    "사양 검토 실행",
    "모순 검출 · 고객 Q&A",
    "변경분 · 영향도",
    "4종 사양서 · 추적표",
    "성능 검증 · 시간 분석",
]

DIFF_STATUS_KO = {
    "UNCHANGED": "동일(중복 제외)",
    "MODIFIED": "수정",
    "ADDED": "신규",
    "DELETED": "삭제",
}

SEV_KO = {
    "critical": "치명 (Critical)",
    "major": "주요 (Major)",
    "minor": "경미 (Minor)",
}

DOMAIN_KO = {
    "BSW": "BSW",
    "CAN": "CAN",
    "Diagnostics": "진단",
    "Failsafe": "안전 보호(Failsafe)",
    "Warning": "경고등",
    "NFR": "비기능 제약",
}

ACTION_KO = {
    "Modify": "사양 수정 필요",
    "Deprecated_Review": "폐기 검토",
    "Add": "신규 추가",
    "Delete": "삭제 검토",
    "Review": "영향 검토 필요",
}

REVIEW_STATUS_OPTIONS = [
    "초안 생성 완료",
    "[보류 / 고객 Q&A 확인 필요]",
    "[주의 / Q&A 검토 권장]",
    "검토 완료",
    "승인 완료",
]

EDITOR_COLUMN_CONFIG = {
    "crs_id": st.column_config.TextColumn("CRS ID"),
    "crs_source_doc": st.column_config.TextColumn("출처 문서"),
    "domain": st.column_config.TextColumn("영역"),
    "title_ko": st.column_config.TextColumn("항목명"),
    "syrs_id": st.column_config.TextColumn("SyRS ID"),
    "srs_id": st.column_config.TextColumn("SRS ID"),
    "syrts_id": st.column_config.TextColumn("SyRTS ID"),
    "srts_ids": st.column_config.TextColumn("SRTS ID 목록"),
    "asil": st.column_config.TextColumn("ASIL"),
    "req_id": st.column_config.TextColumn("요구사항 ID"),
    "parent_syrs_id": st.column_config.TextColumn("상위 SyRS ID"),
    "parent_crs_id": st.column_config.TextColumn("상위 CRS ID"),
    "title": st.column_config.TextColumn("항목명"),
    "description": st.column_config.TextColumn("요구사항 내용", width="large"),
    "parameters": st.column_config.TextColumn("파라미터/조건"),
    "verification": st.column_config.TextColumn("검증 방법"),
    "source_doc": st.column_config.TextColumn("출처 문서"),
    "test_id": st.column_config.TextColumn("시험 ID"),
    "target_req_id": st.column_config.TextColumn("대상 요구사항 ID"),
    "test_type": st.column_config.TextColumn("시험 유형"),
    "precondition": st.column_config.TextColumn("사전 조건", width="medium"),
    "input_condition": st.column_config.TextColumn("입력 조건", width="medium"),
    "expected_result": st.column_config.TextColumn("기대 결과", width="large"),
    "review_status": st.column_config.SelectboxColumn(
        "검토 상태",
        options=REVIEW_STATUS_OPTIONS,
        required=False,
    ),
}

# =====================================================================
# 1. 페이지 설정 및 실무형 미니멀 CSS
# =====================================================================
st.set_page_config(
    page_title="V-SPEC — 자동차 제어기 CRS 사양 검토 · 작성 워크벤치",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Michroma&display=swap');
@import url('https://cdn.jsdelivr.net/gh/sun-typeface/SUIT/fonts/static/woff2/SUIT.css');
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

/* Streamlit 기본 크롬 제거 + 100% 풀폭 */
#MainMenu, footer, header[data-testid="stHeader"] { display: none !important; }
div[data-testid="stAppViewBlockContainer"], .block-container {
    padding-top: 0 !important;
    padding-bottom: 4rem !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    max-width: 100% !important;
}
section[data-testid="stMain"] > div { padding: 0 !important; }
div[data-testid="stVerticalBlock"] { gap: 0 !important; }

html, body, [class*="css"] {
    font-family: 'Pretendard', 'SUIT', -apple-system, 'Malgun Gothic', sans-serif;
    color: #171A20;
}

/* ===== 1. 상단 단일 다크 네비게이션 바 ===== */
.st-key-vspec_navbar {
    background: #111317 !important;
    border-bottom: 1px solid rgba(255,255,255,0.12) !important;
    padding: 10px 40px !important;
    margin: 0 !important;
}
.st-key-vspec_navbar [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 4px !important;
}
.st-key-vspec_navbar .stButton > button {
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    color: #9CA3AF !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    padding: 8px 6px !important;
    min-height: 36px !important;
    box-shadow: none !important;
    white-space: nowrap !important;
    transition: color 0.15s ease, border-color 0.15s ease;
}
.st-key-vspec_navbar .stButton > button:hover {
    color: #FFFFFF !important;
    background: transparent !important;
}
.st-key-vspec_navbar .stButton > button[kind="primary"] {
    color: #FFFFFF !important;
    font-weight: 600 !important;
    border-bottom: 2px solid #FFFFFF !important;
    background: transparent !important;
}
.vspec-brand {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-family: 'Michroma', sans-serif;
    font-size: 14px;
    letter-spacing: 0.24em;
    color: #FFFFFF;
    padding: 6px 0;
    white-space: nowrap;
}
.st-key-nav_briefing_wrap {
    display: flex !important;
    justify-content: flex-end !important;
}
.st-key-nav_briefing_wrap .stButton > button {
    background: transparent !important;
    color: #E5E7EB !important;
    border: 1px solid rgba(255,255,255,0.28) !important;
    border-radius: 3px !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    padding: 5px 12px !important;
    min-height: 32px !important;
}
.st-key-nav_briefing_wrap .stButton > button:hover {
    border-color: #FFFFFF !important;
    color: #FFFFFF !important;
    background: rgba(255,255,255,0.08) !important;
}

/* ===== 2. 단정한 실무 업무 헤더 바 (전 탭 공통) ===== */
.vspec-page-header {
    background: #FAFAFB;
    border-bottom: 1px solid #E5E7EB;
    padding: 20px 0 18px 0;
    margin-bottom: 22px;
}
.vspec-page-header-inner {
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 32px;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 8px;
}
.vspec-page-title {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 21px;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: #171A20;
    margin: 0 0 4px 0;
}
.vspec-page-sub {
    font-size: 13px;
    color: #5C5E62;
    margin: 0;
}
.vspec-ecu-tag {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11.5px;
    color: #374151;
    background: #FFFFFF;
    border: 1px solid #D1D5DB;
    padding: 3px 10px;
    border-radius: 3px;
}

/* ===== 3. 작업 패널 & 차분한 실무 현황 요약 바 ===== */
.st-key-vspec_ws_panel {
    background: #FFFFFF !important;
    border: 1px solid #D1D5DB !important;
    border-radius: 6px !important;
    padding: 20px 24px !important;
    margin-bottom: 20px !important;
}
.ws-summary-strip {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    background: #FAFAFB;
    margin: 18px 0 24px 0;
    overflow: hidden;
}
.ws-summary-cell {
    padding: 13px 16px;
    border-right: 1px solid #E5E7EB;
}
.ws-summary-cell:last-child { border-right: none; }
.ws-summary-lbl {
    font-size: 12px;
    color: #6B7280;
    margin-bottom: 4px;
}
.ws-summary-val {
    font-family: 'SUIT', sans-serif;
    font-size: 20px;
    font-weight: 600;
    color: #111317;
    letter-spacing: -0.02em;
}
.ws-summary-val span {
    font-size: 12px;
    font-weight: 500;
    color: #6B7280;
    margin-left: 4px;
}

/* 2열 미니멀 수평 프로그레스 바 */
.ws-chart-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 48px;
    margin: 10px 0 22px 0;
}
.ws-chart-title {
    font-size: 14.5px;
    font-weight: 600;
    color: #171A20;
    margin-bottom: 3px;
}
.ws-chart-sub {
    font-size: 12px;
    color: #6B7280;
    margin-bottom: 16px;
}
.ws-bar-row {
    display: grid;
    grid-template-columns: 134px 1fr 56px;
    align-items: center;
    gap: 14px;
    margin-bottom: 12px;
    font-size: 13px;
}
.ws-bar-label {
    color: #1F2937;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.ws-bar-track {
    height: 7px;
    background: #E5E7EB;
    border-radius: 2px;
    overflow: hidden;
}
.ws-bar-fill {
    height: 100%;
    border-radius: 2px;
}
.ws-bar-val {
    text-align: right;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12.5px;
    color: #374151;
}

/* ===== 4. 모순 비교 카드 & Diff 박스 ===== */
.conflict-card {
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    background: #FFFFFF;
    margin-bottom: 20px;
    overflow: hidden;
}
.conflict-head {
    padding: 13px 20px;
    border-bottom: 1px solid #E5E7EB;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
}
.conflict-split {
    display: grid;
    grid-template-columns: 1fr 1fr;
}
.conflict-col {
    padding: 16px 20px;
    font-size: 13.5px;
    line-height: 1.65;
    color: #1F2937;
}
.conflict-col:first-child { border-right: 1px solid #E5E7EB; }
.conflict-doc {
    font-family: 'JetBrains Mono', monospace;
    font-size: 11.5px;
    color: #6B7280;
    margin-bottom: 8px;
}
.conflict-qa {
    background: #F8F9FA;
    border-top: 1px solid #E5E7EB;
    padding: 13px 20px;
    font-size: 13.5px;
    line-height: 1.65;
    color: #374151;
}
.diff-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    overflow: hidden;
    margin: 12px 0 24px 0;
    font-size: 13.5px;
    line-height: 1.6;
}
.diff-old { background: #FEF2F2; padding: 15px 18px; border-right: 1px solid #E5E7EB; }
.diff-new { background: #F0FDF4; padding: 15px 18px; }

/* 배지 */
.vbadge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 8px;
    border-radius: 3px;
}
.vb-crit { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
.vb-major { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
.vb-ok { background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; }
.vb-id { background: #F3F4F6; color: #1F2937; border: 1px solid #E5E7EB; }

/* 실행 요약 바 */
.telemetry-bar {
    margin-top: 16px;
    background: #F4F5F7;
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    padding: 10px 16px;
    font-size: 12.5px;
    color: #4B5563;
}

/* 섹션 카드 (성능 검증 · 시간 분석) */
.eval-slot-box {
    border: 1px dashed #CBD5E1;
    border-radius: 4px;
    background: #FAFAFB;
    padding: 18px 22px;
    margin: 14px 0 22px 0;
    font-size: 13.5px;
    line-height: 1.65;
    color: #4B5563;
    word-break: keep-all;
}
.eval-slot-box strong { color: #111317; }

/* 프로젝트 소개 모달 에디토리얼 스타일 */
.brief-head {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 19px;
    font-weight: 600;
    letter-spacing: -0.025em;
    color: #111317;
    margin: 6px 0 6px 0;
}
.brief-sub {
    font-size: 13px;
    color: #6B7280;
    margin: 0 0 20px 0;
    word-break: keep-all;
}
.brief-why-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 24px;
    margin: 8px 0 20px 0;
}
.brief-why-col {
    border-top: 1px solid #D1D5DB;
    padding-top: 14px;
    word-break: keep-all;
}
.brief-why-col strong {
    display: block;
    font-size: 14px;
    font-weight: 600;
    color: #111317;
    margin-bottom: 6px;
}
.brief-why-col span {
    font-size: 13px;
    line-height: 1.6;
    color: #5C5E62;
}
.brief-flow-note {
    border-top: 1px solid #E5E7EB;
    padding-top: 12px;
    margin-top: 12px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    font-size: 12.5px;
    line-height: 1.55;
    color: #5C5E62;
    word-break: keep-all;
}
.brief-flow-note strong {
    display: block;
    color: #111317;
    font-size: 12.5px;
    margin-bottom: 3px;
}
.brief-kpi-list {
    border-top: 1px solid #E5E7EB;
    margin-bottom: 18px;
}
.brief-kpi-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding: 12px 0;
    border-bottom: 1px solid #E5E7EB;
    gap: 12px;
}
.brief-kpi-row .bkr-lbl { font-size: 13px; color: #4B5563; }
.brief-kpi-row .bkr-val { font-family: 'SUIT', sans-serif; font-size: 16px; font-weight: 600; color: #111317; white-space: nowrap; }

/* 내부 서브 탭 가독성 보장 */
.stTabs [data-baseweb="tab-list"] {
    background: transparent !important;
    gap: 20px !important;
    border-bottom: 1px solid #E5E7EB !important;
    margin-bottom: 16px !important;
}
.stTabs [data-baseweb="tab"] {
    color: #6B7280 !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    padding: 10px 4px !important;
}
.stTabs [aria-selected="true"] {
    color: #171A20 !important;
    font-weight: 700 !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: #3E6AE1 !important;
}

.stButton > button, .stDownloadButton > button {
    border-radius: 4px !important;
    font-weight: 600 !important;
}
.vspec-gap-sm { height: 12px; }
.vspec-gap-md { height: 22px; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# =====================================================================
# 2. 헬퍼 함수 (이스케이프 · 파일명 · 비용 추정 · 업로드 파싱 · 스냅샷 · 파이프라인)
# =====================================================================
def _esc(val: object) -> str:
    """원문 내 '<', '>', '&' 기호가 HTML 태그로 오인되지 않도록 이스케이프합니다."""
    return html.escape(str(val if val is not None else ""))


def _safe_file_prefix(ecu_name: str) -> str:
    """다운로드 파일명에 사용할 안전한 제어기(ECU) 접두사를 생성합니다."""
    cleaned = re.sub(r"[^A-Za-z0-9가-힣_-]+", "_", (ecu_name or "").strip()).strip("_")
    upper = cleaned.upper()
    if "BMS" in upper:
        return "BMS"
    if "VCU" in upper:
        return "VCU"
    return cleaned[:24] or "ECU"


def _regenerate_exports(res: Dict) -> Dict:
    """현재 res_c / res_a / res_b 내용을 기반으로 Word 4종과 통합 Excel 1종을 즉시 재생성합니다."""
    ecu = res.get("target_ecu", "EV High-Voltage BMS")
    res["word_paths"] = {
        k: str(v) for k, v in export_four_word_specs(res["res_c"], OUTPUT_DIR, target_ecu=ecu).items()
    }
    res["excel_path"] = str(export_unified_excel(res["res_c"], res["res_a"], res["res_b"], OUTPUT_DIR))
    return res


def _ensure_export_files(res: Dict) -> Dict:
    """클라우드 등 output/ 폴더가 비어 있는 환경에서 스냅샷으로부터 산출물을 즉시 생성합니다."""
    excel_p = Path(res.get("excel_path", "")) if res.get("excel_path") else None
    word_paths = res.get("word_paths") or {}
    missing_word = any(not Path(p).exists() for p in word_paths.values()) or not word_paths
    if not excel_p or not excel_p.exists() or missing_word:
        return _regenerate_exports(res)
    return res


def load_default_snapshot() -> Optional[Dict]:
    """초기 진입 시 빈 화면을 방지하기 위해 경량 사전 검증 결과를 로드합니다."""
    if not SNAPSHOT_PATH.exists():
        return None
    try:
        data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        return _ensure_export_files(data)
    except Exception:
        return None


def estimate_cost_krw(stats: Dict[str, int], model_name: str) -> int:
    """입력·출력·추론 토큰 기준 대략적인 원화(KRW) 비용을 추정합니다."""
    is_flagship = any(k in model_name for k in ("hydrogen", "neon", "carbon", "pro"))
    in_rate = 1.50 if is_flagship else 0.15
    out_rate = 10.00 if is_flagship else 0.60
    usd = (stats.get("prompt_tokens", 0) / 1e6) * in_rate + (
        (stats.get("output_tokens", 0) + stats.get("thoughts_tokens", 0)) / 1e6
    ) * out_rate
    return int(round(usd * 1400))


def parse_uploaded_files(uploaded_files, version: str) -> List[Dict]:
    """업로드 파일(.pdf, .rst, .docx)을 임시 저장 후 실제 파서로 변환합니다."""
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
        if rid.startswith("OEM-"):
            return (0, rid)
        if rid.startswith("FOX-"):
            return (1, rid)
        if rid.startswith("RIT-"):
            return (2, rid)
        return (3, rid)

    target_ids.sort(key=_order_key)
    target_cards = [v2_map[rid] for rid in target_ids]
    gen_count = len(target_cards) if max_spec_items is None else min(len(target_cards), max_spec_items)

    status_slot.markdown(f"`[4/5]` 모듈 C — 변경·신규 {gen_count}건(전체 {len(target_cards)}건 중) 4종 사양서 & 추적표 생성 중...")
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


def _render_page_header(title: str, subtitle: str, ecu_label: Optional[str] = None) -> None:
    """전 탭 상단에 통일된 단정한 실무 헤더 바를 렌더링합니다."""
    ecu_html = f'<div class="vspec-ecu-tag">대상 제어기: {_esc(ecu_label)}</div>' if ecu_label else ""
    st.markdown(
        '<div class="vspec-page-header"><div class="vspec-page-header-inner">'
        f'<div><div class="vspec-page-title">{_esc(title)}</div>'
        f'<div class="vspec-page-sub">{_esc(subtitle)}</div></div>'
        f'{ecu_html}'
        '</div></div>',
        unsafe_allow_html=True,
    )


def _centered_body():
    """화면 좌우 여백을 확보하는 중앙 정렬 컨테이너 컬럼을 반환합니다."""
    _, center, _ = st.columns([0.9, 10.2, 0.9])
    return center


def _build_ws_bar_html(res: Dict) -> str:
    """처리 현황 2열 미니멀 수평 프로그레스 바(파이프라인 흐름 + 5대 영역 분포)를 생성합니다."""
    v2_total = max(len(res["v2_cards"]), 1)
    counts = res["res_b"]["summary"]["counts"]
    unchanged = counts.get("UNCHANGED", 0)
    changed = counts.get("ADDED", 0) + counts.get("MODIFIED", 0)
    spec_c = res["res_c"]
    total_specs = len(spec_c["syrs"]) + len(spec_c["srs"]) + len(spec_c["syrts"]) + len(spec_c["srts"])

    flow_max = max(v2_total, total_specs, 1)
    flow_rows = [
        ("신규 CRS 입력", v2_total, "#171A20"),
        ("중복 자동 제외", unchanged, "#9CA3AF"),
        ("검토·작성 대상", changed, "#3E6AE1"),
        ("4종 초안 생성", total_specs, "#3E6AE1"),
    ]
    left_bars = "".join(
        f'<div class="ws-bar-row">'
        f'<div class="ws-bar-label">{label}</div>'
        f'<div class="ws-bar-track"><div class="ws-bar-fill" style="width:{min(100, max(3, int(val / flow_max * 100)))}%; background:{color};"></div></div>'
        f'<div class="ws-bar-val">{val}건</div>'
        f'</div>'
        for label, val, color in flow_rows
    )

    dom_series = pd.Series([c.get("domain", "BSW") for c in res["v2_cards"]]).value_counts()
    dom_max = max(int(dom_series.max()), 1) if len(dom_series) else 1
    dom_colors = ["#171A20", "#171A20", "#3E6AE1", "#3E6AE1", "#6B7280"]
    right_bars = "".join(
        f'<div class="ws-bar-row">'
        f'<div class="ws-bar-label">{_esc(DOMAIN_KO.get(str(dom), str(dom)))}</div>'
        f'<div class="ws-bar-track"><div class="ws-bar-fill" style="width:{min(100, max(4, int(int(cnt) / dom_max * 100)))}%; background:{dom_colors[idx % len(dom_colors)]};"></div></div>'
        f'<div class="ws-bar-val">{int(cnt)}건</div>'
        f'</div>'
        for idx, (dom, cnt) in enumerate(dom_series.items())
    )

    return (
        '<div class="ws-chart-grid">'
        '<div>'
        '<div class="ws-chart-title">V-모델 파이프라인 처리 흐름</div>'
        f'<div class="ws-chart-sub">{v2_total}건 입력 → {unchanged}건 중복 제외 → {changed}건 변경·신규 → {total_specs}건 초안 생성</div>'
        f'{left_bars}'
        '</div>'
        '<div>'
        '<div class="ws-chart-title">5대 제어기 영역별 분포</div>'
        '<div class="ws-chart-sub">BSW · CAN · 경고등 · 진단 · Failsafe 비중</div>'
        f'{right_bars}'
        '</div>'
        '</div>'
    )


def _merge_editor_changes(full_rows: List[Dict], edited_df: pd.DataFrame, orig_indices: List[int]) -> bool:
    """st.data_editor에서 수정된 행을 원본 full_rows에 반영하고 변경 여부를 반환합니다."""
    changed = False
    edited_records = edited_df.to_dict(orient="records")
    for pos, orig_idx in enumerate(orig_indices):
        if pos >= len(edited_records):
            break
        new_row = edited_records[pos]
        old_row = full_rows[orig_idx]
        for col, new_val in new_row.items():
            if col not in old_row:
                continue
            old_val = old_row[col]
            # pandas NaN 처리 및 list 타입 컬럼(parameters 등) 안전 복원
            if pd.isna(new_val) if not isinstance(new_val, list) else False:
                new_val = "" if not isinstance(old_val, list) else []
            if isinstance(old_val, list) and isinstance(new_val, str):
                parsed_list = [x.strip() for x in new_val.split(",") if x.strip()]
                if parsed_list != old_val:
                    old_row[col] = parsed_list
                    changed = True
            elif str(new_val) != str(old_val):
                old_row[col] = new_val
                changed = True
    return changed


# =====================================================================
# 3. 세션 상태 초기화 · 프로젝트 소개 팝업 · 상단 네비게이션 바
# =====================================================================
if "active_tab" not in st.session_state or st.session_state["active_tab"] not in NAV_TABS:
    st.session_state["active_tab"] = "사양 검토 실행"
if "target_ecu" not in st.session_state:
    st.session_state["target_ecu"] = "EV High-Voltage BMS"
if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = load_default_snapshot()
if "manual_edit_count" not in st.session_state:
    st.session_state["manual_edit_count"] = 0


@st.dialog("V-SPEC 프로젝트 소개", width="large")
def _show_project_briefing() -> None:
    """목적 · 처리 흐름 · 검증 결과를 간결하게 안내하는 3탭 팝업입니다."""
    t_why, t_how, t_res = st.tabs(["목적", "처리 흐름", "검증 요약"])

    with t_why:
        st.markdown(
            '<div class="brief-head">왜 V-SPEC을 만들었는가</div>'
            '<div class="brief-sub">자동차 전장 수주(RFQ) 단계에서 반복되는 3가지 수작업 병목을 개발 착수 전에 해소합니다.</div>'
            '<div class="brief-why-grid">'
            '<div class="brief-why-col">'
            '<strong>반복 중복 검토 해소</strong>'
            '<span>수백 페이지 한·영 CRS 중 기존 양산 사양과 겹치는 항목을 자동 제외해 변경·신규 검토에 집중합니다.</span>'
            '</div>'
            '<div class="brief-why-col">'
            '<strong>숨은 안전 로직 모순 차단</strong>'
            '<span>복수 문서에 흩어진 수치·타이밍·Failsafe 충돌을 개발 전 검출해 고객 개정 요청서(Q&amp;A)를 작성합니다.</span>'
            '</div>'
            '<div class="brief-why-col">'
            '<strong>사양서·추적표 오류 예방</strong>'
            '<span>V-모델 4종 사양서와 양방향 RTM 초안을 자동 작성하고, ID 누락·수치 변형을 프로그램적으로 검증합니다.</span>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    with t_how:
        flow_svg = (
            '<svg viewBox="0 0 820 245" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:100%; height:auto; display:block;">'
            '<text x="102" y="18" text-anchor="middle" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">입력 문서 (3종 구분)</text>'
            '<text x="412" y="18" text-anchor="middle" fill="#111317" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">AI 엔진 처리 흐름</text>'
            '<text x="718" y="18" text-anchor="middle" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">자동 생성 산출물 (5종)</text>'
            '<rect x="12" y="34" width="180" height="56" rx="4" fill="#FAFAFB" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="26" y="56" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">기존 양산 CRS (v1)</text>'
            '<text x="26" y="75" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">과거 기준 사양 · 중복 대조</text>'
            '<rect x="12" y="104" width="180" height="56" rx="4" fill="#FFFFFF" stroke="#111317" stroke-width="1.4"/>'
            '<circle cx="24" cy="123" r="3" fill="#3E6AE1"/>'
            '<text x="34" y="127" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">신규 수주 CRS (v2)</text>'
            '<text x="26" y="146" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">한·영 신규 요구사양</text>'
            '<rect x="12" y="174" width="180" height="56" rx="4" fill="#FAFAFB" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="26" y="196" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">사내 기준 템플릿</text>'
            '<text x="26" y="215" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">BMS_SRS_v1.0.docx</text>'
            '<rect x="252" y="34" width="320" height="56" rx="4" fill="#FFFFFF" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="268" y="55" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">1. 모순 검출 · v2 내부 교차 검증</text>'
            '<text x="268" y="74" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">한·영 하이브리드 RAG → 모순 검출 · 보류/주의 연동</text>'
            '<rect x="252" y="104" width="320" height="56" rx="4" fill="#FFFFFF" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="268" y="125" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">2. 변경분 추출 · v1 ↔ v2 2단계 Diff</text>'
            '<text x="268" y="144" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">해시 고속 스킵 + 의미 비교 → 중복 제외 · 영향도 분석</text>'
            '<rect x="252" y="174" width="320" height="56" rx="4" fill="#FFFFFF" stroke="#3E6AE1" stroke-width="1.4"/>'
            '<text x="268" y="195" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">3. 사양서 초안 생성 · 검증 · 사람 편집</text>'
            '<text x="268" y="214" fill="#3E6AE1" font-family="Pretendard, sans-serif" font-size="11">ID·수치 무결성 검증 후 화면 직접 수정·내보내기</text>'
            '<rect x="628" y="46" width="180" height="74" rx="4" fill="#FAFAFB" stroke="#D1D5DB" stroke-width="1.2"/>'
            '<text x="642" y="70" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">Word 4종 사양서</text>'
            '<text x="642" y="90" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">SyRS · SRS · SyRTS · SRTS</text>'
            '<text x="642" y="107" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="10.5">편집 내용 즉시 반영 (.docx)</text>'
            '<rect x="628" y="140" width="180" height="74" rx="4" fill="#FAFAFB" stroke="#D1D5DB" stroke-width="1.2"/>'
            '<text x="642" y="164" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">통합 추적표 · Q&amp;A</text>'
            '<text x="642" y="184" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">고객 개정 요청서 + RTM</text>'
            '<text x="642" y="201" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="10.5">7개 시트 통합 출력 (.xlsx)</text>'
            '<path d="M192 62 L222 62 L222 124 L250 124" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M192 132 L250 132" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M192 132 L222 132 L222 62 L250 62" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M192 202 L250 202" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M412 90 L412 104" stroke="#D1D5DB" stroke-width="1.2" stroke-dasharray="3 3"/>'
            '<path d="M412 160 L412 174" stroke="#3E6AE1" stroke-width="1.4"/>'
            '<path d="M572 62 L600 62 L600 172 L626 172" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M572 202 L600 202 L600 84 L626 84" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M572 202 L626 188" stroke="#D1D5DB" stroke-width="1.3"/>'
            '</svg>'
        )
        st.markdown(
            '<div class="brief-head">문서 구분 및 자동 생성 흐름</div>'
            '<div class="brief-sub">기존 CRS · 신규 CRS · 사내 템플릿을 역할별로 분리해 5종 산출물로 변환합니다.</div>'
            f'{flow_svg}'
            '<div class="brief-flow-note">'
            '<div><strong>기존 CRS (v1)</strong>양산 기준선으로, 신규 문서에서 중복 항목을 자동 제외하는 대조 기준입니다.</div>'
            '<div><strong>신규 CRS (v2)</strong>이번 수주에서 받은 한·영 요구사양으로, 모순 검출과 변경분 추출 대상입니다.</div>'
            '<div><strong>사내 템플릿</strong>생성될 4종 사양서의 양식 기준이자 기존 사양 영향도를 추적합니다.</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    with t_res:
        st.markdown(
            '<div class="brief-head">1차 검증 요약 및 상세 보기</div>'
            '<div class="brief-sub">공식 표준 355건(AUTOSAR · foxBMS · RIT-EVT) 1차 검증 결과이며, 상세 성적표와 미사용 문서 재측정은 상단 [성능 검증 · 시간 분석] 탭에서 확인하실 수 있습니다.</div>'
            '<div class="brief-kpi-list">'
            '<div class="brief-kpi-row"><span class="bkr-lbl">모순 판별 25쌍 벤치마크 (1차 검증)</span><span class="bkr-val">재현율 100% / 정밀도 100%</span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">변경분(Diff) 4클래스 분류 정확도</span><span class="bkr-val">98.88% (중복 75.2% 제외)</span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">ID 참조 오류율 / 핵심 수치 보존율</span><span class="bkr-val">0.0% / 100.0%</span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">타 제어기(VCU) 실시간 확장 실증</span><span class="bkr-val">7건 입력 · 모순 2건 · 20항목 생성</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

    _, btn_r = st.columns([2.4, 1.4])
    with btn_r:
        if st.button("성능 검증 · 시간 분석 보기", key="brief_go_eval", type="primary", width="stretch"):
            st.session_state["active_tab"] = "성능 검증 · 시간 분석"
            st.rerun()


with st.container(key="vspec_navbar"):
    c_brand, c_t0, c_t1, c_t2, c_t3, c_t4, c_brief = st.columns([1.45, 1.15, 1.45, 1.15, 1.35, 1.45, 1.2])
    with c_brand:
        st.markdown(
            '<div class="vspec-brand">'
            '<svg width="20" height="16" viewBox="0 0 24 20" fill="none">'
            '<path d="M2 2.5L12 17.5L22 2.5" stroke="#FFFFFF" stroke-width="2" stroke-linecap="square"/>'
            '<path d="M6.8 9.5H17.2" stroke="#3E6AE1" stroke-width="1.8" stroke-linecap="square"/>'
            '</svg>'
            '<span>V-SPEC</span>'
            '</div>',
            unsafe_allow_html=True,
        )
    for col, tab_name in zip([c_t0, c_t1, c_t2, c_t3, c_t4], NAV_TABS):
        with col:
            is_active = st.session_state["active_tab"] == tab_name
            if st.button(
                tab_name,
                key=f"nav_{tab_name}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["active_tab"] = tab_name
                st.rerun()
    with c_brief:
        with st.container(key="nav_briefing_wrap"):
            if st.button("프로젝트 소개", key="nav_briefing", type="secondary", width="stretch"):
                _show_project_briefing()

active_tab = st.session_state["active_tab"]


# =====================================================================
# TAB 1: 사양 검토 실행 (기본 첫 화면 — 작업 패널 최상단 배치)
# =====================================================================
if active_tab == "사양 검토 실행":
    res = st.session_state.get("pipeline_result")
    _render_page_header(
        "사양 검토 실행",
        "고객요구사양서(CRS)를 선택하거나 업로드하여 모순 검출, 변경분 추출, V-모델 4종 사양서 초안을 생성합니다.",
        ecu_label=st.session_state.get("target_ecu", "EV High-Voltage BMS"),
    )

    def _restore_bms_callback() -> None:
        """위젯 생성 전 콜백에서 안전하게 EV BMS 355건 사전 검증 결과와 제어기 이름을 복원합니다."""
        snap = load_default_snapshot()
        if snap:
            st.session_state["pipeline_result"] = snap
            st.session_state["target_ecu"] = "EV High-Voltage BMS"
            st.session_state["ws_input_mode"] = MODE_BMS
            st.session_state["prev_input_mode"] = MODE_BMS
            st.session_state["manual_edit_count"] = 0

    with _centered_body():
        with st.container(key="vspec_ws_panel"):
            col_in1, col_in2, col_in3 = st.columns([1.65, 1.1, 0.9])
            with col_in1:
                input_mode = st.radio(
                    "입력 데이터 소스",
                    [MODE_BMS, MODE_VCU, MODE_UPLOAD],
                    key="ws_input_mode",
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
            with col_in3:
                model_choice = st.selectbox(
                    "추론 모델",
                    ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon"],
                    index=0,
                    help="기본 gemini-3.8-flash는 고속·저비용입니다. VCU 7건 실시간 체험은 약 10초 내외로 완료됩니다.",
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

            with st.expander("고급 실행 설정 (한·영 교차 임베딩 RAG 및 생성 상한)"):
                c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.0, 1.0])
                with c1:
                    max_pairs = st.slider(
                        "모듈 A 최대 검사 후보 쌍",
                        min_value=16,
                        max_value=100,
                        value=50,
                        step=2,
                        help="문서별 균등 쿼터(라운드 로빈)로 한·영 교차 후보를 우선 추출합니다.",
                    )
                with c2:
                    max_spec_slider = st.slider(
                        "모듈 C 최대 생성 건수 (0=전체)",
                        min_value=0,
                        max_value=100,
                        value=20,
                        step=5,
                        help="신규 파일 업로드 시 응답 속도와 비용을 제어합니다. 0은 변경·신규 전체 생성.",
                    )
                with c3:
                    default_cache_val = False if input_mode == MODE_VCU else True
                    use_cache = st.checkbox(
                        "캐시 재사용 (data/cache)",
                        value=default_cache_val,
                        help="VCU 실시간 체험은 실제 API 호출 검증을 위해 기본 해제(오류 시 백업 캐시 폴백)됩니다.",
                    )
                with c4:
                    use_embeddings = st.checkbox(
                        "임베딩 하이브리드 RAG",
                        value=True,
                        help="한·영 교차 모순 검출 핵심 (압축 .npz 캐시 재사용)",
                    )

            uploaded_v1, uploaded_v2, uploaded_srs = None, None, None
            if input_mode == MODE_UPLOAD:
                st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
                u1, u2, u3 = st.columns(3)
                with u1:
                    uploaded_v1 = st.file_uploader("기존 양산 CRS (v1, 선택)", type=["pdf", "rst", "docx"], accept_multiple_files=True)
                with u2:
                    uploaded_v2 = st.file_uploader("신규 수주 CRS (v2, 필수)", type=["pdf", "rst", "docx"], accept_multiple_files=True)
                with u3:
                    uploaded_srs = st.file_uploader("기존 기준 SRS (선택, .docx)", type=["docx"], accept_multiple_files=False)
                vcu_v1_p, vcu_v2_p = DEMO_DIR / "VCU_CRS_v1.docx", DEMO_DIR / "VCU_CRS_v2.docx"
                if vcu_v1_p.exists() and vcu_v2_p.exists():
                    dl1, dl2, _ = st.columns([1.2, 1.2, 2.6])
                    with dl1:
                        st.download_button("테스트용 샘플 v1 (.docx)", vcu_v1_p.read_bytes(), file_name="VCU_CRS_v1.docx", width="stretch")
                    with dl2:
                        st.download_button("테스트용 샘플 v2 (.docx)", vcu_v2_p.read_bytes(), file_name="VCU_CRS_v2.docx", width="stretch")

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

            show_restore = bool(res and not res.get("is_snapshot"))
            if show_restore:
                btn_c1, btn_c2, _ = st.columns([1.9, 1.2, 1.9])
            else:
                btn_c1, _ = st.columns([1.9, 3.1])

            with btn_c1:
                btn_label = (
                    "EV BMS 355건 사전 검증 결과 불러오기 (캐시 0원)"
                    if input_mode == MODE_BMS
                    else ("VCU 7건 실시간 AI 검토 실행" if input_mode == MODE_VCU else "업로드 CRS 사양 검토 실행")
                )
                run_btn = st.button(btn_label, key="btn_run_pipeline", type="primary", width="stretch")

            if show_restore:
                with btn_c2:
                    st.button("EV BMS 355건 복원", key="btn_restore_bms", on_click=_restore_bms_callback, width="stretch")

        if run_btn:
            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
            pbar = st.progress(5)
            status_slot = st.empty()
            try:
                if input_mode == MODE_BMS:
                    status_slot.markdown("`[1/2]` EV BMS 355건 사전 검증 결과 로드 중...")
                    pbar.progress(50)
                    snap = load_default_snapshot()
                    if snap:
                        snap["target_ecu"] = clean_ecu
                        snap = _regenerate_exports(snap)
                        pbar.progress(100)
                        status_slot.markdown("`완료` EV BMS 355건 사전 검증 결과 로드 완료 (캐시 0원)")
                        st.session_state["pipeline_result"] = snap
                        st.session_state["manual_edit_count"] = 0
                        st.rerun()
                    else:
                        raise FileNotFoundError("사전 검증 스냅샷(default_snapshot.json)을 찾을 수 없습니다.")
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
                    st.session_state["manual_edit_count"] = 0
                    st.rerun()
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
                    st.session_state["manual_edit_count"] = 0
                    st.rerun()
            except Exception as e:
                st.error(f"파이프라인 실행 중 오류가 발생했습니다: {e}")

        # 차분한 실무 처리 현황 요약 + 2열 수평 바 + 실행 요약 바
        res = st.session_state.get("pipeline_result")
        if res:
            counts = res["res_b"]["summary"]["counts"]
            v2_cnt = len(res["v2_cards"])
            unchanged_cnt = counts.get("UNCHANGED", 0)
            target_cnt = counts.get("ADDED", 0) + counts.get("MODIFIED", 0)
            conf_cnt = res["res_a"]["conflicts_count"]
            sc = res["res_c"]
            spec_cnt = len(sc["syrs"]) + len(sc["srs"]) + len(sc["syrts"]) + len(sc["srts"])

            st.markdown(
                '<div class="ws-summary-strip">'
                f'<div class="ws-summary-cell"><div class="ws-summary-lbl">입력 CRS 항목</div><div class="ws-summary-val">{v2_cnt}건<span>v1 {len(res["v1_cards"])}건 대비</span></div></div>'
                f'<div class="ws-summary-cell"><div class="ws-summary-lbl">중복 제외</div><div class="ws-summary-val">{unchanged_cnt}건<span>{res["res_b"]["summary"]["dedup_ratio_pct"]}%</span></div></div>'
                f'<div class="ws-summary-cell"><div class="ws-summary-lbl">검토·작성 대상</div><div class="ws-summary-val">{target_cnt}건<span>수정 {counts.get("MODIFIED", 0)} · 신규 {counts.get("ADDED", 0)}</span></div></div>'
                f'<div class="ws-summary-cell"><div class="ws-summary-lbl">검출된 모순</div><div class="ws-summary-val">{conf_cnt}건<span>후보 {res["res_a"]["candidate_pairs_checked"]}쌍</span></div></div>'
                f'<div class="ws-summary-cell"><div class="ws-summary-lbl">4종 초안 생성</div><div class="ws-summary-val">{spec_cnt}항목<span>RTM {len(sc["rtm"])}건</span></div></div>'
                '</div>',
                unsafe_allow_html=True,
            )

            st.markdown(_build_ws_bar_html(res), unsafe_allow_html=True)

            st_stats = res["api_stats"]
            mode_tag = "사전 검증 결과 로드" if res.get("is_snapshot") else "실시간 파이프라인 실행"
            st.markdown(
                f'<div class="telemetry-bar">'
                f'<strong>실행 요약</strong> &nbsp;|&nbsp; {mode_tag} &nbsp;·&nbsp; '
                f'제어기: {_esc(res.get("target_ecu", "BMS"))} &nbsp;·&nbsp; '
                f'모델: {_esc(res["model"])} &nbsp;·&nbsp; '
                f'실시간 API 호출: {st_stats["api_calls"]}회 &nbsp;·&nbsp; '
                f'캐시 재사용: {st_stats["cache_hits"]}회 &nbsp;·&nbsp; '
                f'토큰(입력/출력/추론): {st_stats["prompt_tokens"]:,} / {st_stats["output_tokens"]:,} / {st_stats.get("thoughts_tokens", 0):,} &nbsp;·&nbsp; '
                f'예상 비용: 약 ₩{res["est_cost_krw"]:,}'
                f'</div>',
                unsafe_allow_html=True,
            )


# =====================================================================
# TAB 2: 모순 검출 · 고객 Q&A (모듈 A)
# =====================================================================
elif active_tab == "모순 검출 · 고객 Q&A":
    res = st.session_state.get("pipeline_result")
    _render_page_header(
        "모순 검출 · 고객 Q&A",
        "신규 CRS 문서 간 상충되는 조항을 좌우로 대조하고 고객사 개정 요청서(Q&A) 초안을 검토합니다.",
        ecu_label=res.get("target_ecu") if res else None,
    )
    with _centered_body():
        if not res:
            st.info("[사양 검토 실행] 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            res = _ensure_export_files(res)
            prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))
            conflicts = res["res_a"].get("conflicts", [])

            c_top1, c_top2 = st.columns([3.5, 1.3])
            with c_top1:
                sev_filter = st.radio(
                    "심각도 필터",
                    ["전체", "치명 (Critical)", "주요 (Major)", "경미 (Minor)"],
                    horizontal=True,
                )
            with c_top2:
                excel_bytes = Path(res["excel_path"]).read_bytes()
                st.download_button(
                    "고객 개정 요청서 (.xlsx)",
                    data=excel_bytes,
                    file_name=f"{prefix}_RTM_v2.0.xlsx",
                    width="stretch",
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

            sev_key_map = {
                "전체": None,
                "치명 (Critical)": "critical",
                "주요 (Major)": "major",
                "경미 (Minor)": "minor",
            }
            target_sev = sev_key_map[sev_filter]
            filtered = [
                c for c in conflicts
                if target_sev is None or str(c.get("severity", "")).lower() == target_sev
            ]
            if not filtered:
                st.info("선택한 심각도에 해당하는 검출 모순이 없습니다.")
            for conf in filtered:
                sev_low = str(conf.get("severity", "Major")).lower()
                sev_label = SEV_KO.get(sev_low, str(conf.get("severity", "주요")))
                bcls = "vb-crit" if sev_low == "critical" else "vb-major"
                hold_tag = "사양서 보류 연동" if sev_low == "critical" else "사양서 주의 연동"
                st.markdown(
                    '<div class="conflict-card">'
                    '<div class="conflict-head">'
                    f'<div><span class="vbadge {bcls}">{_esc(sev_label)}</span> &nbsp;<strong>{_esc(conf.get("conflict_type", "정합성 모순"))}</strong></div>'
                    f'<div><span class="vbadge vb-id">{_esc(conf.get("id_a"))}</span> vs <span class="vbadge vb-id">{_esc(conf.get("id_b"))}</span></div>'
                    '</div>'
                    '<div class="conflict-split">'
                    '<div class="conflict-col">'
                    f'<div class="conflict-doc">{_esc(conf.get("doc_a", ""))}</div>'
                    f'<div>{_esc(conf.get("desc_a", ""))}</div>'
                    '</div>'
                    '<div class="conflict-col">'
                    f'<div class="conflict-doc">{_esc(conf.get("doc_b", ""))}</div>'
                    f'<div>{_esc(conf.get("desc_b", ""))}</div>'
                    '</div>'
                    '</div>'
                    '<div class="conflict-qa">'
                    f'<strong>모순 요약:</strong> {_esc(conf.get("summary", ""))}<br/>'
                    f'<strong>고객사 개정 요청(Q&amp;A):</strong> {_esc(conf.get("customer_qa_draft", ""))} &nbsp;'
                    f'<span class="vbadge vb-major">{hold_tag}</span>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )


# =====================================================================
# TAB 3: 변경분 · 영향도 (모듈 B)
# =====================================================================
elif active_tab == "변경분 · 영향도":
    res = st.session_state.get("pipeline_result")
    _render_page_header(
        "변경분 · 영향도",
        "기존 양산 CRS(v1) 대비 동일(중복 제외) 항목을 걸러내고 수정·신규·삭제 조항과 기존 기준 SRS 영향도를 추적합니다.",
        ecu_label=res.get("target_ecu") if res else None,
    )
    with _centered_body():
        if not res:
            st.info("[사양 검토 실행] 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            diff_items = res["res_b"]["diff_items"]
            counts = res["res_b"]["summary"]["counts"]
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("동일(중복 제외)", f"{counts.get('UNCHANGED', 0)}건")
            d2.metric("수정", f"{counts.get('MODIFIED', 0)}건")
            d3.metric("신규", f"{counts.get('ADDED', 0)}건")
            d4.metric("삭제", f"{counts.get('DELETED', 0)}건")

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
            hide_unchanged = st.checkbox("동일(중복 제외) 항목 숨기기", value=True)
            shown = [d for d in diff_items if not (hide_unchanged and d["status"] == "UNCHANGED")]
            df_diff = pd.DataFrame(
                [
                    {
                        "CRS ID": d["req_id"],
                        "변경 구분": DIFF_STATUS_KO.get(d["status"], d["status"]),
                        "영역": DOMAIN_KO.get(str(d.get("domain", "")), str(d.get("domain", ""))),
                        "출처 문서": d.get("source_doc", ""),
                        "항목명": d.get("title", ""),
                        "변경 요약": d.get("change_summary", ""),
                    }
                    for d in shown
                ]
            )
            st.dataframe(df_diff, width="stretch", hide_index=True)

            mod_items = [d for d in diff_items if d["status"] == "MODIFIED" and d.get("v1_excerpt")]
            if mod_items:
                st.markdown('<div class="vspec-gap-md"></div>', unsafe_allow_html=True)
                st.markdown("#### 수정 항목 전·후 원문 비교")
                sel_id = st.selectbox("비교할 요구사항 선택", [m["req_id"] for m in mod_items])
                chosen = next(m for m in mod_items if m["req_id"] == sel_id)
                st.markdown(
                    '<div class="diff-grid">'
                    f'<div class="diff-old"><strong style="color:#DC2626;">- 기존 양산 기준 (v1)</strong><br/>{_esc(chosen.get("v1_excerpt", ""))}</div>'
                    f'<div class="diff-new"><strong style="color:#047857;">+ 신규 수주 요구 (v2)</strong><br/>{_esc(chosen.get("v2_excerpt", ""))}</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
            st.markdown("#### 기존 기준 사양서(SRS) 영향도")
            impacts = res["res_b"].get("srs_impacts", [])
            if impacts:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "변경 CRS ID": i["crs_id"],
                                "변경 구분": DIFF_STATUS_KO.get(i["diff_status"], i["diff_status"]),
                                "영향 기존 SRS ID": ", ".join(i["impacted_srs_ids"]),
                                "권장 조치": ACTION_KO.get(i["action"], i["action"]),
                            }
                            for i in impacts
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption("기존 기준 SRS와 직접 연결된 수정·삭제 영향 항목이 없습니다.")


# =====================================================================
# TAB 4: 4종 사양서 · 추적표 (모듈 C — 인라인 직접 편집 + 즉시 내보내기 반영)
# =====================================================================
elif active_tab == "4종 사양서 · 추적표":
    res = st.session_state.get("pipeline_result")
    _render_page_header(
        "4종 사양서 · 추적표",
        "AI가 생성한 SyRS · SRS · SyRTS · SRTS 초안과 추적표(RTM)를 화면에서 직접 수정하고 Word·Excel로 즉시 내려받습니다.",
        ecu_label=res.get("target_ecu") if res else None,
    )
    with _centered_body():
        if not res:
            st.info("[사양 검토 실행] 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            res = _ensure_export_files(res)
            prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))

            # 상단 다운로드 바 슬롯: 아래 st.data_editor 수정 감지 후 최신 파일 바이트로 채움
            dl_slot = st.empty()
            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

            edit_bar_l, edit_bar_r = st.columns([2.4, 2.6])
            with edit_bar_l:
                only_flagged = st.checkbox("보류 / 주의 항목만 필터링", value=False)
            with edit_bar_r:
                st.caption("표의 셀을 더블클릭해 문구·파라미터·검토 상태를 직접 수정하면 상단 Word 4종 및 Excel 다운로드에 즉시 반영됩니다.")

            spec_c = res["res_c"]

            def _filter_with_idx(rows: List[Dict]) -> tuple[pd.DataFrame, List[int]]:
                indices = []
                display_rows = []
                for idx, r in enumerate(rows):
                    if only_flagged and not ("보류" in str(r.get("review_status", "")) or "주의" in str(r.get("review_status", ""))):
                        continue
                    indices.append(idx)
                    # 리스트형 필드(parameters 등)는 편집 가능한 쉼표 문자열로 표시
                    row_copy = {
                        k: (", ".join(map(str, v)) if isinstance(v, list) else v)
                        for k, v in r.items()
                    }
                    display_rows.append(row_copy)
                return pd.DataFrame(display_rows), indices

            any_edited = False
            st_rtm, st_syrs, st_srs, st_syrts, st_srts = st.tabs(
                [
                    f"추적표 RTM ({len(spec_c['rtm'])})",
                    f"시스템 요구사양 SyRS ({len(spec_c['syrs'])})",
                    f"SW 요구사양 SRS ({len(spec_c['srs'])})",
                    f"시스템 시험사양 SyRTS ({len(spec_c['syrts'])})",
                    f"SW 시험사양 SRTS ({len(spec_c['srts'])})",
                ]
            )

            tab_specs = [
                (st_rtm, "rtm", "editor_rtm"),
                (st_syrs, "syrs", "editor_syrs"),
                (st_srs, "srs", "editor_srs"),
                (st_syrts, "syrts", "editor_syrts"),
                (st_srts, "srts", "editor_srts"),
            ]
            for tab_obj, key_name, editor_key in tab_specs:
                with tab_obj:
                    df_src, orig_idxs = _filter_with_idx(spec_c[key_name])
                    if df_src.empty:
                        st.info("표시할 항목이 없습니다.")
                    else:
                        edited_df = st.data_editor(
                            df_src,
                            key=f"{editor_key}_{prefix}_{only_flagged}",
                            column_config=EDITOR_COLUMN_CONFIG,
                            width="stretch",
                            hide_index=True,
                            num_rows="fixed",
                        )
                        if _merge_editor_changes(spec_c[key_name], edited_df, orig_idxs):
                            any_edited = True

            if any_edited:
                res = _regenerate_exports(res)
                st.session_state["pipeline_result"] = res
                st.session_state["manual_edit_count"] = st.session_state.get("manual_edit_count", 0) + 1

            with dl_slot.container():
                b1, b2, b3, b4, b5, b_stat = st.columns([1.45, 1.15, 1.05, 1.2, 1.1, 3.05])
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
                with b_stat:
                    edit_cnt = st.session_state.get("manual_edit_count", 0)
                    if edit_cnt > 0:
                        st.markdown(
                            f'<div style="padding-top:8px; text-align:right;"><span class="vbadge vb-ok">사용자 수정 {edit_cnt}회 산출물 반영 완료</span></div>',
                            unsafe_allow_html=True,
                        )


# =====================================================================
# TAB 5: 성능 검증 · 시간 분석 (정량 성적표 · 튜닝 이력 · 2단계 재측정 슬롯)
# =====================================================================
elif active_tab == "성능 검증 · 시간 분석":
    _render_page_header(
        "성능 검증 · 시간 분석",
        "1차 검증 정량 성적표, 5단계 튜닝 기록, 미사용 고객 문서(Hold-out) 재측정 및 사람 검수·수정 시간 분석을 확인합니다.",
    )
    with _centered_body():
        st.markdown("#### 1. 1차 검증 정량 KPI 성적표 (EV High-Voltage BMS 공식 표준 355건)")
        kpi_df = pd.DataFrame(
            [
                ["모듈 A — 모순 판별기 (25쌍 벤치마크)", "재현율 / 정밀도", "≥ 85% / ≥ 80%", "100.0% / 100.0% (TP=13, FP=0)", "기준 충족"],
                ["모듈 A — End-to-End RAG 후보 검색", "후보군 포함률", "참고 지표", "84.6% (11/13)", "확인 완료"],
                ["모듈 B — 변경분(Diff) 분류", "4클래스 전수 정확도", "≥ 90%", "98.88% (354/358)", "기준 충족"],
                ["모듈 C — ID 참조 무결성", "존재하지 않는 ID 비율", "0.0%", "0.0% (0/114)", "기준 충족"],
                ["모듈 C — 핵심 수치 보존율", "본문·시험 조건 수치 일치율", "≥ 95%", "100.0% (28/28)", "기준 충족"],
                ["모듈 C — 양방향 추적성", "CRS → 4종 사양서 연결률", "100%", "100.0% (88/88)", "기준 충족"],
            ],
            columns=["평가 항목", "측정 지표", "목표 기준", "실측 결과", "판정"],
        )
        st.dataframe(kpi_df, width="stretch", hide_index=True)

        st.markdown('<div class="vspec-gap-md"></div>', unsafe_allow_html=True)
        st.markdown("#### 2. 모듈 A 5단계 엔지니어링 튜닝 (Ablation) 기록 — 재현율 38.5% → 100.0%")
        abl_df = pd.DataFrame(
            [
                ["R1", "gemini-3.8-flash, 본문 700자 절단, batch=8", "38.5% (5/13)", "100.0%"],
                ["R2", "본문 제한 2,500자 복구 + 일반 판별 원칙 보강", "53.9% (7/13)", "100.0%"],
                ["R3", "JSON CoT 근거(reasoning) + batch=4 + gemini-4-hydrogen", "61.5% (8/13)", "100.0%"],
                ["R4", "단일 ECU 동시 만족 전제 추가 (정답 유출 0% 유지)", "76.9% (10/13)", "100.0%"],
                ["R5", "2-Tier 하이브리드 (모듈 A: gemini-4-neon)", "100.0% (13/13)", "100.0%"],
            ],
            columns=["라운드", "적용 개선 사항", "재현율 (Recall)", "정밀도 (Precision)"],
        )
        st.dataframe(abl_df, width="stretch", hide_index=True)

        st.markdown('<div class="vspec-gap-md"></div>', unsafe_allow_html=True)
        st.markdown("#### 3. 미사용 고객 문서(Hold-out) 일반화 재측정 및 사람 검수·수정 시간 분석")
        st.markdown(
            '<div class="eval-slot-box">'
            '<strong>2단계 일반화 검증 및 실무 시간 분석 반영 예정 구역</strong><br/>'
            '• <b>미사용 문서(Unseen Hold-out) 재측정</b>: 프롬프트와 엔진을 고정(Frozen)한 상태에서 조정에 사용하지 않은 신규 고객 CRS 문서 세트로 모순 검출 재현율·정밀도, 변경분 정확도, 수치 보존율을 재측정하여 이 영역에 수록합니다.<br/>'
            '• <b>사람 검수·수정 소요 시간 비교</b>: [순수 수작업 초안 작성 시간] vs [AI 초안 생성 시간 + 엔지니어 직접 검수·인라인 수정 시간] 실측 데이터를 함께 제시합니다.'
            '</div>',
            unsafe_allow_html=True,
        )
