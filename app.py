"""
V-SPEC — 자동차 제어기(ECU) V-모델 CRS 자동 검토 · 사양서 생성 워크벤치

특징:
- 무채색 테슬라 미니멀 디자인 (이모지 0개 · 그라데이션 0% · V-라인 SVG 로고 · Michroma + SUIT)
- HTML 시안(ui_preview.html)과 동일한 단일 다크 네비게이션 바 · 풀폭 히어로 · 1120px 중앙 정렬 본문
- 100% 실제 Python 파이프라인(parser -> RAG -> 모듈 A/B/C -> validator -> exporter) 실시간 연동
- 3가지 평가자 친화 모드: EV BMS 355건(2-Tier 완료) / VCU 7건 실시간 라이브 체험 / 내 CRS 직접 업로드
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

MODE_BMS = "기본 EV BMS 전체 검증 (355건 · 2-Tier 완료 결과)"
MODE_VCU = "실시간 AI 라이브 체험 (VCU 미니 CRS 7건 · 약 10초)"
MODE_UPLOAD = "내 제어기 CRS 파일 직접 업로드 (.pdf / .rst / .docx)"

NAV_TABS = ["Home", "Workspace", "Conflicts", "Changes", "Specs & RTM"]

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

/* ===== 1. 상단 단일 다크 네비게이션 바 (HTML 시안과 동일) ===== */
.st-key-vspec_navbar {
    background: #111317 !important;
    border-bottom: 1px solid rgba(255,255,255,0.12) !important;
    padding: 10px 44px !important;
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
    font-size: 13.5px !important;
    font-weight: 500 !important;
    padding: 8px 10px !important;
    min-height: 36px !important;
    box-shadow: none !important;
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
    letter-spacing: 0.28em;
    color: #FFFFFF;
    padding: 6px 0;
    white-space: nowrap;
}
.vspec-ecu-wrap {
    display: flex;
    justify-content: flex-end;
    align-items: center;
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
    padding: 5px 14px !important;
    min-height: 32px !important;
}
.st-key-nav_briefing_wrap .stButton > button:hover {
    border-color: #FFFFFF !important;
    color: #FFFFFF !important;
    background: rgba(255,255,255,0.08) !important;
}

/* 프로젝트 브리핑 모달 전용 에디토리얼 스타일 (순백색 + 얇은 선 + 타이포 위계) */
.brief-head {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 20px;
    font-weight: 600;
    letter-spacing: -0.025em;
    color: #111317;
    margin: 6px 0 6px 0;
}
.brief-sub {
    font-size: 13.5px;
    color: #6B7280;
    margin: 0 0 24px 0;
    word-break: keep-all;
}
.brief-why-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 28px;
    margin: 8px 0 24px 0;
}
.brief-why-col {
    border-top: 1px solid #D1D5DB;
    padding-top: 16px;
    word-break: keep-all;
}
.brief-why-num {
    font-family: 'SUIT', sans-serif;
    font-size: 32px;
    font-weight: 600;
    letter-spacing: -0.03em;
    color: #111317;
    line-height: 1.1;
    margin-bottom: 10px;
}
.brief-why-num em { font-style: normal; color: #3E6AE1; }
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
    padding-top: 14px;
    margin-top: 14px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 18px;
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
.brief-result-grid {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 32px;
    align-items: center;
    margin: 4px 0 22px 0;
}
.brief-kpi-list {
    border-top: 1px solid #E5E7EB;
}
.brief-kpi-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding: 13px 0;
    border-bottom: 1px solid #E5E7EB;
    gap: 12px;
}
.brief-kpi-row .bkr-lbl {
    font-size: 13px;
    color: #4B5563;
}
.brief-kpi-row .bkr-val {
    font-family: 'SUIT', sans-serif;
    font-size: 18px;
    font-weight: 600;
    color: #111317;
    white-space: nowrap;
}
.brief-kpi-row .bkr-val em {
    font-style: normal;
    color: #3E6AE1;
}

/* ===== 2. Home 풀폭 다크 히어로 & CTA 버튼 ===== */
.st-key-vspec_home_hero {
    background: #111317 !important;
    padding: 56px 24px 52px 24px !important;
    border-bottom: 1px solid #232730 !important;
    margin: 0 !important;
}
.vspec-hero-text {
    text-align: center;
    color: #FFFFFF;
}
.vspec-hero-text h1 {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 44px;
    font-weight: 600;
    letter-spacing: -0.03em;
    color: #FFFFFF;
    margin: 0 0 12px 0;
}
.vspec-hero-text p {
    font-size: 16px;
    color: #9CA3AF;
    margin: 0 0 28px 0;
}
.st-key-vspec_home_hero .stButton > button[kind="primary"] {
    background: #3E6AE1 !important;
    color: #FFFFFF !important;
    border: 1px solid #3E6AE1 !important;
    border-radius: 4px !important;
    font-weight: 600 !important;
    font-size: 14px !important;
    padding: 10px 18px !important;
    margin-top: 22px !important;
}
.st-key-vspec_home_hero .stButton > button[kind="primary"]:hover {
    background: #345AC4 !important;
    border-color: #345AC4 !important;
}
.st-key-vspec_home_hero .stButton > button[kind="secondary"] {
    background: transparent !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255,255,255,0.28) !important;
    border-radius: 4px !important;
    font-weight: 500 !important;
    font-size: 14px !important;
    padding: 10px 18px !important;
    margin-top: 22px !important;
}
.st-key-vspec_home_hero .stButton > button[kind="secondary"]:hover {
    border-color: #FFFFFF !important;
    background: rgba(255,255,255,0.06) !important;
}

/* ===== 3. Workspace 풀폭 다크 커맨드 배너 ===== */
.st-key-vspec_ws_hero {
    background: #111317 !important;
    padding: 42px 24px 40px 24px !important;
    border-bottom: 1px solid #232730 !important;
    margin: 0 !important;
}
.ws-hero-title {
    text-align: center;
    color: #FFFFFF;
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 32px;
    font-weight: 600;
    letter-spacing: -0.025em;
    margin: 0 0 8px 0;
}
.ws-hero-sub {
    text-align: center;
    color: #9CA3AF;
    font-size: 14px;
    margin: 0 0 28px 0;
}
.ws-kpi-strip {
    max-width: 960px;
    margin: 0 auto;
    padding-top: 26px;
    border-top: 1px solid rgba(255,255,255,0.12);
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    text-align: center;
}
.ws-kpi-item {
    border-right: 1px solid rgba(255,255,255,0.10);
    padding: 4px 12px;
}
.ws-kpi-item:last-child { border-right: none; }
.ws-kpi-num {
    font-family: 'SUIT', sans-serif;
    font-size: 34px;
    font-weight: 600;
    letter-spacing: -0.03em;
    color: #FFFFFF;
    line-height: 1.15;
}
.ws-kpi-label {
    font-size: 12px;
    color: #9CA3AF;
    margin-top: 6px;
}

/* ===== 4. Home 대형 3열 지표 & Workspace 2열 수평 바 차트 ===== */
.vspec-stat-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 44px;
    margin: 44px 0 32px 0;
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

.ws-chart-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 56px;
    margin: 34px 0 24px 0;
}
.ws-chart-title {
    font-size: 15px;
    font-weight: 600;
    color: #171A20;
    margin-bottom: 4px;
}
.ws-chart-sub {
    font-size: 12.5px;
    color: #6B7280;
    margin-bottom: 20px;
}
.ws-bar-row {
    display: grid;
    grid-template-columns: 118px 1fr 56px;
    align-items: center;
    gap: 14px;
    margin-bottom: 14px;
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

/* ===== 5. 콘텐츠 탭 상단 헤더 바 (Conflicts / Changes / Specs & RTM) ===== */
.vspec-page-header {
    background: #FAFAFB;
    border-bottom: 1px solid #E5E7EB;
    padding: 28px 0 22px 0;
    margin-bottom: 28px;
}
.vspec-page-header-inner {
    max-width: 1120px;
    margin: 0 auto;
    padding: 0 32px;
}
.vspec-page-title {
    font-family: 'SUIT', 'Pretendard', sans-serif;
    font-size: 24px;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: #171A20;
    margin: 0 0 6px 0;
}
.vspec-page-sub {
    font-size: 13.5px;
    color: #6B7280;
    margin: 0;
}

/* Workspace 컨트롤 패널 박스 */
.st-key-vspec_ws_panel {
    background: #FAFAFB !important;
    border: 1px solid #E5E7EB !important;
    border-radius: 6px !important;
    padding: 20px 24px !important;
    margin-top: 28px !important;
}

/* ===== 6. 모순 비교 카드 & Diff 박스 (넉넉한 여백) ===== */
.conflict-card {
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    background: #FFFFFF;
    margin-bottom: 22px;
    overflow: hidden;
}
.conflict-head {
    padding: 14px 22px;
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
    padding: 18px 22px;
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
    padding: 14px 22px;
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
    margin: 14px 0 28px 0;
    font-size: 13.5px;
    line-height: 1.6;
}
.diff-old { background: #FEF2F2; padding: 16px 20px; border-right: 1px solid #E5E7EB; }
.diff-new { background: #F0FDF4; padding: 16px 20px; }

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

/* 텔레메트리 바 */
.telemetry-bar {
    margin-top: 20px;
    background: #F4F5F7;
    border: 1px solid #E5E7EB;
    border-radius: 4px;
    padding: 11px 16px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: #4B5563;
}

/* Specs & RTM 내부 서브 탭(RTM / SyRS / SRS / SyRTS / SRTS) 가독성 보장 */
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

/* 일반 버튼 테슬라 각진 스타일 */
.stButton > button, .stDownloadButton > button {
    border-radius: 4px !important;
    font-weight: 600 !important;
}

/* 본문 블록 간 적절한 수직 간격 복원 */
.vspec-gap-sm { height: 12px; }
.vspec-gap-md { height: 22px; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

VMODEL_SVG = (
    '<div style="max-width:740px; margin:0 auto;">'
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
    in_rate = 1.50 if is_flagship else 0.15
    out_rate = 10.00 if is_flagship else 0.60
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


def _render_page_header(title: str, subtitle: str) -> None:
    """콘텐츠 탭(Conflicts / Changes / Specs & RTM) 상단의 통일된 헤더 바를 렌더링합니다."""
    st.markdown(
        f'<div class="vspec-page-header"><div class="vspec-page-header-inner">'
        f'<div class="vspec-page-title">{_esc(title)}</div>'
        f'<div class="vspec-page-sub">{_esc(subtitle)}</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )


def _centered_body():
    """화면 좌우 여백을 확보하는 중앙 정렬 컨테이너 컬럼을 반환합니다."""
    _, center, _ = st.columns([0.9, 10.2, 0.9])
    return center


def _build_ws_bar_html(res: Dict) -> str:
    """HTML 시안과 동일한 2열 미니멀 수평 프로그레스 바(파이프라인 흐름 + 5대 영역 분포)를 생성합니다."""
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
        ("변경·신규 선별", changed, "#3E6AE1"),
        ("4종 사양서 생성", total_specs, "#3E6AE1"),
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
        f'<div class="ws-bar-label">{_esc(dom)}</div>'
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


# =====================================================================
# 3. 세션 상태 초기화 및 상단 단일 다크 네비게이션 바
# =====================================================================
if "active_tab" not in st.session_state:
    st.session_state["active_tab"] = "Home"
if "target_ecu" not in st.session_state:
    st.session_state["target_ecu"] = "EV High-Voltage BMS"
if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = load_default_snapshot()
if "ws_guide_seen" not in st.session_state:
    st.session_state["ws_guide_seen"] = False


@st.dialog("체험 안내")
def _show_workspace_guide() -> None:
    """Workspace 첫 진입 시 1회 표시되는 미니멀 이용 안내 팝업입니다."""
    st.markdown(
        """
        <div style="word-break:keep-all; line-height:1.65; font-size:14px; color:#1F2937; margin:4px 0 26px 0;">
          <div style="margin-bottom:16px;">
            <div style="font-weight:700; color:#111317; margin-bottom:3px;">1) EV BMS 전체 검증 (355건)</div>
            <div style="color:#4B5563;">완료된 결과가 로드되어 있어 상단 <span style="font-family:'JetBrains Mono',monospace; font-size:12px; background:#F3F4F6; color:#111317; padding:1px 6px; border-radius:3px;">Conflicts · Changes · Specs &amp; RTM</span> 탭에서 바로 확인할 수 있습니다.</div>
          </div>
          <div style="margin-bottom:16px;">
            <div style="font-weight:700; color:#111317; margin-bottom:3px;">2) VCU 실시간 AI 체험 (7건)</div>
            <div style="color:#4B5563;">파일 없이 버튼 한 번으로 약 10초 만에 실시간 AI 분석을 직접 체험할 수 있습니다.</div>
          </div>
          <div>
            <div style="font-weight:700; color:#111317; margin-bottom:3px;">3) 내 파일 직접 업로드</div>
            <div style="color:#4B5563;"><span style="font-family:'JetBrains Mono',monospace; font-size:12px; background:#F3F4F6; color:#111317; padding:1px 6px; border-radius:3px;">.pdf / .rst / .docx</span> 사양서를 올리거나 내장 샘플을 내려받아 테스트할 수 있습니다.</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("확인하고 시작하기", key="close_ws_guide", type="primary", width="stretch"):
        st.rerun()

@st.dialog("V-SPEC 프로젝트 소개", width="large")
def _show_project_briefing() -> None:
    """에디토리얼 키노트 3탭(목적 · 방법 · 결과) 브리핑 팝업입니다."""
    t_why, t_how, t_res = st.tabs(["목적", "방법", "결과"])

    with t_why:
        st.markdown(
            '<div class="brief-head">왜 V-SPEC을 만들었는가</div>'
            '<div class="brief-sub">자동차 전장 수주(RFQ) 단계에서 반복되는 3가지 수작업 병목을 개발 착수 전에 해소합니다.</div>'
            '<div class="brief-why-grid">'
            '<div class="brief-why-col">'
            '<div class="brief-why-num">75<em>%</em></div>'
            '<strong>반복 중복 검토</strong>'
            '<span>수백 페이지 한·영 CRS 중 대다수가 기존 양산 사양과 겹쳐 초기 검토 공수가 과다 소요됩니다.</span>'
            '</div>'
            '<div class="brief-why-col">'
            '<div class="brief-why-num">13<em>건</em></div>'
            '<strong>숨은 안전 로직 모순</strong>'
            '<span>복수 문서에 흩어진 수치·타이밍·Failsafe 충돌을 놓치면 개발 후반부 치명적 재작업이 발생합니다.</span>'
            '</div>'
            '<div class="brief-why-col">'
            '<div class="brief-why-num">0<em>%</em></div>'
            '<strong>추적성 오류 차단</strong>'
            '<span>4종 V-모델 사양서와 RTM을 수작업 작성할 때 생기는 ID 누락·오기를 프로그램적으로 차단합니다.</span>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    with t_how:
        flow_svg = (
            '<svg viewBox="0 0 820 250" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:100%; height:auto; display:block;">'
            # 컬럼 헤더 (에디토리얼 톤)
            '<text x="102" y="18" text-anchor="middle" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">입력 문서 (3종 구분)</text>'
            '<text x="412" y="18" text-anchor="middle" fill="#111317" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">AI 엔진 처리 흐름</text>'
            '<text x="718" y="18" text-anchor="middle" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11.5" font-weight="600">자동 생성 산출물 (5종)</text>'
            # 입력 3종 (화이트 + 얇은 회색 선)
            '<rect x="12" y="34" width="180" height="58" rx="4" fill="#FAFAFB" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="26" y="57" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">기존 양산 CRS (v1)</text>'
            '<text x="26" y="76" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">과거 기준 사양 3권 · 276건</text>'

            '<rect x="12" y="106" width="180" height="58" rx="4" fill="#FFFFFF" stroke="#111317" stroke-width="1.4"/>'
            '<circle cx="24" cy="125" r="3" fill="#3E6AE1"/>'
            '<text x="34" y="129" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">신규 수주 CRS (v2)</text>'
            '<text x="26" y="148" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">한·영 신규 요구 5권 · 355건</text>'

            '<rect x="12" y="178" width="180" height="58" rx="4" fill="#FAFAFB" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="26" y="201" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">사내 기준 템플릿</text>'
            '<text x="26" y="220" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">BMS_SRS_v1.0.docx · 31건</text>'

            # 중앙 엔진 3단계
            '<rect x="252" y="34" width="320" height="58" rx="4" fill="#FFFFFF" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="268" y="56" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">1. 모순 검출  ·  v2 내부 교차 검증</text>'
            '<text x="268" y="75" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">한·영 하이브리드 RAG + neon → 모순 13건 · 보류 태그</text>'

            '<rect x="252" y="106" width="320" height="58" rx="4" fill="#FFFFFF" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="268" y="128" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">2. 변경분 추출  ·  v1 ↔ v2 2단계 Diff</text>'
            '<text x="268" y="147" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11">해시 스킵 + 의미 비교 → 중복 75.2% 제거 · 88건 선별</text>'

            '<rect x="252" y="178" width="320" height="58" rx="4" fill="#FFFFFF" stroke="#3E6AE1" stroke-width="1.4"/>'
            '<text x="268" y="200" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">3. 사양서 생성 &amp; 무결성 검증</text>'
            '<text x="268" y="219" fill="#3E6AE1" font-family="Pretendard, sans-serif" font-size="11">선별 88건 + 사내 템플릿 결합 · ID 오류 0% · 수치 100%</text>'

            # 출력 2그룹
            '<rect x="628" y="48" width="180" height="76" rx="4" fill="#FAFAFB" stroke="#D1D5DB" stroke-width="1.2"/>'
            '<text x="642" y="72" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">Word 4종 사양서</text>'
            '<text x="642" y="92" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">SyRS · SRS · SyRTS · SRTS</text>'
            '<text x="642" y="109" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="10.5">총 440개 항목 자동 작성 (.docx)</text>'

            '<rect x="628" y="144" width="180" height="76" rx="4" fill="#FAFAFB" stroke="#D1D5DB" stroke-width="1.2"/>'
            '<text x="642" y="168" fill="#111317" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="600">통합 RTM · Q&amp;A</text>'
            '<text x="642" y="188" fill="#4B5563" font-family="Pretendard, sans-serif" font-size="11">고객 개정 요청서 + 추적성</text>'
            '<text x="642" y="205" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="10.5">7개 시트 통합 출력 (.xlsx)</text>'

            # 연결선 (절제된 얇은 선)
            '<path d="M192 63 L222 63 L222 126 L250 126" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M192 135 L250 135" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M192 135 L222 135 L222 63 L250 63" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M192 207 L250 207" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M412 92 L412 106" stroke="#D1D5DB" stroke-width="1.2" stroke-dasharray="3 3"/>'
            '<path d="M412 164 L412 178" stroke="#3E6AE1" stroke-width="1.4"/>'
            '<path d="M572 63 L600 63 L600 176 L626 176" stroke="#D1D5DB" stroke-width="1.3"/>'
            '<path d="M572 207 L600 207 L600 86 L626 86" stroke="#3E6AE1" stroke-width="1.5"/>'
            '<path d="M572 207 L626 192" stroke="#D1D5DB" stroke-width="1.3"/>'
            '</svg>'
        )
        st.markdown(
            '<div class="brief-head">문서를 어떻게 구분하고, 무엇을 새로 만드는가</div>'
            '<div class="brief-sub">기존 사양 · 신규 요구 · 사내 양식을 역할별로 분리해 중복 없는 5종 산출물로 자동 변환합니다.</div>'
            f'{flow_svg}'
            '<div class="brief-flow-note">'
            '<div><strong>기존 CRS (v1)</strong>이미 검증된 양산 기준선으로, 신규 문서에서 중복 항목을 자동 제거하는 대조 기준입니다.</div>'
            '<div><strong>신규 CRS (v2)</strong>이번 수주에서 받은 한·영 요구사양으로, 내부 모순 검출과 변경분 추출의 핵심 대상입니다.</div>'
            '<div><strong>사내 템플릿 (SRS v1.0)</strong>생성될 4종 사양서의 양식 기준이자, 변경으로 인해 수정이 필요한 기존 조항을 추적합니다.</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    with t_res:
        tuning_svg = (
            '<svg viewBox="0 0 380 180" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:100%; height:auto; display:block;">'
            '<text x="38" y="14" fill="#6B7280" font-family="Pretendard, sans-serif" font-size="11" font-weight="600">모순 검출 재현율(Recall) 5단계 개선 추이</text>'
            '<line x1="38" y1="34" x2="362" y2="34" stroke="#F3F4F6" stroke-width="1"/>'
            '<line x1="38" y1="88" x2="362" y2="88" stroke="#F3F4F6" stroke-width="1"/>'
            '<line x1="38" y1="142" x2="362" y2="142" stroke="#E5E7EB" stroke-width="1.2"/>'
            '<text x="32" y="38" text-anchor="end" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="9.5">100%</text>'
            '<text x="32" y="92" text-anchor="end" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="9.5">50%</text>'
            '<text x="32" y="146" text-anchor="end" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="9.5">0%</text>'
            '<polyline points="66,100 134,84 202,75 270,59 338,34" fill="none" stroke="#3E6AE1" stroke-width="2.2"/>'
            '<circle cx="66" cy="100" r="4" fill="#FFFFFF" stroke="#9CA3AF" stroke-width="2"/>'
            '<text x="66" y="117" text-anchor="middle" fill="#6B7280" font-family="JetBrains Mono, monospace" font-size="10">38.5%</text>'
            '<text x="66" y="160" text-anchor="middle" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="10">R1</text>'
            '<circle cx="134" cy="84" r="4" fill="#FFFFFF" stroke="#9CA3AF" stroke-width="2"/>'
            '<text x="134" y="73" text-anchor="middle" fill="#6B7280" font-family="JetBrains Mono, monospace" font-size="10">53.9%</text>'
            '<text x="134" y="160" text-anchor="middle" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="10">R2</text>'
            '<circle cx="202" cy="75" r="4" fill="#FFFFFF" stroke="#3E6AE1" stroke-width="2"/>'
            '<text x="202" y="64" text-anchor="middle" fill="#4B5563" font-family="JetBrains Mono, monospace" font-size="10">61.5%</text>'
            '<text x="202" y="160" text-anchor="middle" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="10">R3</text>'
            '<circle cx="270" cy="59" r="4.5" fill="#FFFFFF" stroke="#3E6AE1" stroke-width="2"/>'
            '<text x="270" y="48" text-anchor="middle" fill="#3E6AE1" font-family="JetBrains Mono, monospace" font-size="10">76.9%</text>'
            '<text x="270" y="160" text-anchor="middle" fill="#9CA3AF" font-family="JetBrains Mono, monospace" font-size="10">R4</text>'
            '<circle cx="338" cy="34" r="5.5" fill="#3E6AE1" stroke="#FFFFFF" stroke-width="2"/>'
            '<text x="338" y="23" text-anchor="middle" fill="#111317" font-family="JetBrains Mono, monospace" font-size="10.5" font-weight="700">100%</text>'
            '<text x="338" y="160" text-anchor="middle" fill="#111317" font-family="JetBrains Mono, monospace" font-size="10" font-weight="600">R5</text>'
            '<text x="202" y="176" text-anchor="middle" fill="#9CA3AF" font-family="Pretendard, sans-serif" font-size="10">정답지 유출 0%(Zero-Leakage) · 전 라운드 Precision 100%</text>'
            '</svg>'
        )
        st.markdown(
            '<div class="brief-head">공식 표준 355건 실측 검증 결과</div>'
            '<div class="brief-sub">AUTOSAR R21/23 · foxBMS 2 · RIT-EVT 원문 기준 전 KPI 목표를 초과 달성했습니다.</div>'
            '<div class="brief-result-grid">'
            f'<div>{tuning_svg}</div>'
            '<div class="brief-kpi-list">'
            '<div class="brief-kpi-row"><span class="bkr-lbl">모순 검출 Recall / Precision</span><span class="bkr-val">100<em>%</em> / 100<em>%</em></span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">변경분(Diff) 분류 정확도</span><span class="bkr-val">98.88<em>%</em></span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">ID 오류율 / 핵심 수치 보존</span><span class="bkr-val">0.0<em>%</em> / 100<em>%</em></span></div>'
            '<div class="brief-kpi-row"><span class="bkr-lbl">자동 생성 · 타 제어기 실증</span><span class="bkr-val">440<em>건</em> · VCU</span></div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
    _, btn_right = st.columns([2.5, 1.3])
    with btn_right:
        if st.button("워크벤치로 이동 →", key="brief_go_ws", type="primary", width="stretch"):
            st.session_state["active_tab"] = "Workspace"
            st.rerun()


with st.container(key="vspec_navbar"):
    c_brand, c_t0, c_t1, c_t2, c_t3, c_t4, c_brief = st.columns([2.2, 0.75, 0.95, 0.85, 0.85, 1.15, 2.25])
    with c_brand:
        st.markdown(
            '<div class="vspec-brand">'
            '<svg width="22" height="18" viewBox="0 0 24 20" fill="none">'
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
        _, b_right = st.columns([1.15, 1.1])
        with b_right:
            with st.container(key="nav_briefing_wrap"):
                if st.button("프로젝트 소개", key="nav_briefing", type="secondary", width="stretch"):
                    _show_project_briefing()

active_tab = st.session_state["active_tab"]


# =====================================================================
# TAB 1: HOME (무채색 테슬라 랜딩 + V-모델 SVG + CTA 버튼 2개 + KPI)
# =====================================================================
if active_tab == "Home":
    with st.container(key="vspec_home_hero"):
        st.markdown(
            '<div class="vspec-hero-text">'
            '<h1>자동차 사양서, 자동으로 완성하다</h1>'
            '<p>수백 개 한·영 CRS의 수작업 반복 검토와 설계 모순을 개발 전에 끝내는 V-모델 워크벤치</p>'
            f'{VMODEL_SVG}'
            '</div>',
            unsafe_allow_html=True,
        )
        _, cta_l, cta_r, _ = st.columns([3.7, 1.3, 1.3, 3.7])
        with cta_l:
            if st.button("워크벤치 시작하기", key="hero_go_ws", type="primary", width="stretch"):
                st.session_state["active_tab"] = "Workspace"
                st.rerun()
        with cta_r:
            if st.button("생성 결과 보기", key="hero_go_specs", type="secondary", width="stretch"):
                st.session_state["active_tab"] = "Specs & RTM"
                st.rerun()

    with _centered_body():
        st.markdown(
            '<div class="vspec-stat-grid">'
            '<div class="vspec-stat-col">'
            '<div class="vspec-stat-big">75.2<span>%</span></div>'
            '<div class="vspec-stat-title">중복 자동 제거</div>'
            '<div class="vspec-stat-desc">기존 양산 CRS와 겹치는 수백 건의 수작업 반복 검토 제거</div>'
            '</div>'
            '<div class="vspec-stat-col">'
            '<div class="vspec-stat-big">100<span>%</span></div>'
            '<div class="vspec-stat-title">정합성 모순 검출</div>'
            '<div class="vspec-stat-desc">문서 간 수치·안전 로직 충돌로 인한 후반부 재작업 차단</div>'
            '</div>'
            '<div class="vspec-stat-col">'
            '<div class="vspec-stat-big">4<span>종</span></div>'
            '<div class="vspec-stat-title">사양서 · RTM 생성</div>'
            '<div class="vspec-stat-desc">수작업 ID 누락·오기 없이 SyRS·SRS·시험사양서 자동 작성</div>'
            '</div>'
            '</div>',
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

        st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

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


# =====================================================================
# TAB 2: WORKSPACE (다크 커맨드 배너 + 3모드 컨트롤 + 2열 수평 바 차트)
# =====================================================================
elif active_tab == "Workspace":
    if not st.session_state.get("ws_guide_seen", False):
        st.session_state["ws_guide_seen"] = True
        _show_workspace_guide()

    res = st.session_state.get("pipeline_result")

    # 상단 풀폭 다크 커맨드 배너 + 4열 대형 KPI (HTML 시안과 동일)
    with st.container(key="vspec_ws_hero"):
        st.markdown(
            '<div class="ws-hero-title">검토 파이프라인 실행</div>'
            '<div class="ws-hero-sub">제어기 CRS 문서를 업로드하거나 기본 검증·VCU 체험 세트로 실시간 파이프라인을 실행합니다.</div>',
            unsafe_allow_html=True,
        )
        if res:
            sc = res["res_c"]
            total_specs = len(sc["syrs"]) + len(sc["srs"]) + len(sc["syrts"]) + len(sc["srts"])
            st.markdown(
                '<div class="ws-kpi-strip">'
                f'<div class="ws-kpi-item"><div class="ws-kpi-num">{len(res["v2_cards"])}</div><div class="ws-kpi-label">신규 CRS 항목</div></div>'
                f'<div class="ws-kpi-item"><div class="ws-kpi-num">{res["res_b"]["summary"]["dedup_ratio_pct"]}%</div><div class="ws-kpi-label">중복 제거율</div></div>'
                f'<div class="ws-kpi-item"><div class="ws-kpi-num">{res["res_a"]["conflicts_count"]}</div><div class="ws-kpi-label">검출된 모순</div></div>'
                f'<div class="ws-kpi-item"><div class="ws-kpi-num">{total_specs}</div><div class="ws-kpi-label">생성 사양·시험 항목</div></div>'
                '</div>',
                unsafe_allow_html=True,
            )

    def _restore_bms_callback() -> None:
        """위젯 생성 전 콜백에서 안전하게 EV BMS 355건 스냅샷과 제어기 이름을 복원합니다."""
        snap = load_default_snapshot()
        if snap:
            st.session_state["pipeline_result"] = snap
            st.session_state["target_ecu"] = "EV High-Voltage BMS"
            st.session_state["ws_input_mode"] = MODE_BMS
            st.session_state["prev_input_mode"] = MODE_BMS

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
                    "LLM 모델",
                    ["gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon"],
                    index=0,
                    help="기본 gemini-3.8-flash는 고속·저비용입니다. VCU 라이브 체험은 약 10초 내외로 완료됩니다.",
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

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
                btn_c1, btn_c2, _ = st.columns([1.8, 1.2, 2.0])
            else:
                btn_c1, _ = st.columns([1.8, 3.2])

            with btn_c1:
                btn_label = (
                    "2-Tier 전체 검증 결과 확인 (캐시 0원)"
                    if input_mode == MODE_BMS
                    else ("VCU 7건 실시간 AI 파이프라인 실행" if input_mode == MODE_VCU else "업로드 CRS 파이프라인 실행")
                )
                run_btn = st.button(btn_label, type="primary", width="stretch")

            if show_restore:
                with btn_c2:
                    st.button("EV BMS 355건 복원", key="btn_restore_bms", on_click=_restore_bms_callback, width="stretch")

        if run_btn:
            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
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
                        st.rerun()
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
                    st.rerun()
            except Exception as e:
                st.error(f"파이프라인 실행 중 오류가 발생했습니다: {e}")

        # 하단 2열 미니멀 수평 프로그레스 바 차트 + 텔레메트리
        res = st.session_state.get("pipeline_result")
        if res:
            st.markdown(_build_ws_bar_html(res), unsafe_allow_html=True)
            st_stats = res["api_stats"]
            mode_tag = "SNAPSHOT PRELOAD" if res.get("is_snapshot") else "LIVE PIPELINE"
            st.markdown(
                f'<div class="telemetry-bar">'
                f'API TELEMETRY ({mode_tag}) &nbsp;|&nbsp; ECU: {_esc(res.get("target_ecu", "BMS"))} &nbsp;·&nbsp; '
                f'Model: {_esc(res["model"])} &nbsp;·&nbsp; '
                f'Live Calls: {st_stats["api_calls"]} &nbsp;·&nbsp; '
                f'Cache Hits: {st_stats["cache_hits"]} &nbsp;·&nbsp; '
                f'Tokens(In/Out/Think): {st_stats["prompt_tokens"]:,} / {st_stats["output_tokens"]:,} / {st_stats.get("thoughts_tokens", 0):,} &nbsp;·&nbsp; '
                f'Est. Cost: ~₩{res["est_cost_krw"]:,}'
                f'</div>',
                unsafe_allow_html=True,
            )


# =====================================================================
# TAB 3: CONFLICTS (모듈 A — 정합성 모순 검토)
# =====================================================================
elif active_tab == "Conflicts":
    _render_page_header(
        "정합성 모순 검토 (Conflicts)",
        "신규 CRS 문서 간 모순 조항 좌우 비교 및 고객사 개정 요청서(Q&A) 초안",
    )
    with _centered_body():
        res = st.session_state.get("pipeline_result")
        if not res:
            st.info("Workspace 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            res = _ensure_export_files(res)
            prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))
            conflicts = res["res_a"].get("conflicts", [])

            c_top1, c_top2 = st.columns([3.5, 1.3])
            with c_top1:
                sev_filter = st.radio("심각도 필터", ["전체", "Critical", "Major", "Minor"], horizontal=True)
            with c_top2:
                excel_bytes = Path(res["excel_path"]).read_bytes()
                st.download_button(
                    "고객 개정 요청서 (.xlsx)",
                    data=excel_bytes,
                    file_name=f"{prefix}_RTM_v2.0.xlsx",
                    width="stretch",
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)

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
                    '<div class="conflict-card">'
                    '<div class="conflict-head">'
                    f'<div><span class="vbadge {bcls}">{_esc(sev.upper())}</span> &nbsp;<strong>{_esc(conf.get("conflict_type", "정합성 모순"))}</strong></div>'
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
# TAB 4: CHANGES (모듈 B — 변경분 Diff & 기존 SRS 영향도)
# =====================================================================
elif active_tab == "Changes":
    _render_page_header(
        "변경분 분석 · 기존 사양서 영향도 (Changes)",
        "기존 기준 CRS(v1) 대비 중복 항목 자동 제거 및 수정·신규·삭제 조항 추적",
    )
    with _centered_body():
        res = st.session_state.get("pipeline_result")
        if not res:
            st.info("Workspace 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            diff_items = res["res_b"]["diff_items"]
            counts = res["res_b"]["summary"]["counts"]
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("UNCHANGED (중복)", counts.get("UNCHANGED", 0))
            d2.metric("MODIFIED (수정)", counts.get("MODIFIED", 0))
            d3.metric("ADDED (신규)", counts.get("ADDED", 0))
            d4.metric("DELETED (삭제)", counts.get("DELETED", 0))

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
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

            mod_items = [d for d in diff_items if d["status"] == "MODIFIED" and d.get("v1_excerpt")]
            if mod_items:
                st.markdown('<div class="vspec-gap-md"></div>', unsafe_allow_html=True)
                st.markdown("#### 수정(MODIFIED) 항목 전·후 비교")
                sel_id = st.selectbox("비교할 요구사항 선택", [m["req_id"] for m in mod_items])
                chosen = next(m for m in mod_items if m["req_id"] == sel_id)
                st.markdown(
                    '<div class="diff-grid">'
                    f'<div class="diff-old"><strong style="color:#DC2626;">- v1 (기존)</strong><br/>{_esc(chosen.get("v1_excerpt", ""))}</div>'
                    f'<div class="diff-new"><strong style="color:#047857;">+ v2 (신규)</strong><br/>{_esc(chosen.get("v2_excerpt", ""))}</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            st.markdown('<div class="vspec-gap-sm"></div>', unsafe_allow_html=True)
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


# =====================================================================
# TAB 5: SPECS & RTM (모듈 C — 4종 사양서 초안 & 양방향 추적성 다운로드)
# =====================================================================
elif active_tab == "Specs & RTM":
    _render_page_header(
        "4종 사양서 초안 · 양방향 추적성 (Specs & RTM)",
        "SyRS · SRS · SyRTS · SRTS Word 4종 및 통합 RTM Excel 다운로드",
    )
    with _centered_body():
        res = st.session_state.get("pipeline_result")
        if not res:
            st.info("Workspace 탭에서 파이프라인을 먼저 실행해 주세요.")
        else:
            res = _ensure_export_files(res)
            prefix = _safe_file_prefix(res.get("target_ecu", "BMS"))

            # HTML 시안과 동일한 콤팩트 좌측 정렬 5종 다운로드 버튼 그룹
            b1, b2, b3, b4, b5, _ = st.columns([1.45, 1.15, 1.05, 1.2, 1.1, 3.05])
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

            st.markdown('<div class="vspec-gap-md"></div>', unsafe_allow_html=True)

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
