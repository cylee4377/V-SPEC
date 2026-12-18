"""
V-SPEC 최종 보고서 Phase 2 고해상도 아키텍처 다이어그램 3종 렌더러.

순수 HTML/CSS/SVG 템플릿을 생성한 뒤 로컬 Google Chrome(--headless=new)으로
Retina 2x 고해상도 PNG 3종을 자동 출력합니다. (외부 API 호출 0회, 오프라인 100% 동작)

출력 파일:
  1. report/assets/fig03_as_is_vs_to_be.png
  2. report/assets/fig04_system_architecture.png
  3. report/assets/fig04_paseo_orchestration.png
"""

from __future__ import annotations

import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = ROOT_DIR / "report" / "assets"
CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]

COMMON_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: var(--w);
    height: var(--h);
    overflow: hidden;
    background: #FFFFFF;
    color: #0F172A;
    font-family: "Pretendard", "Malgun Gothic", "Segoe UI", -apple-system, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .mono { font-family: "JetBrains Mono", "Consolas", monospace; }
  .canvas {
    width: var(--w);
    height: var(--h);
    background: #FFFFFF;
    padding: 30px 36px 26px;
    display: flex;
    flex-direction: column;
    position: relative;
  }
  .fig-header {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    border-bottom: 2px solid #0F172A;
    padding-bottom: 12px;
    margin-bottom: 20px;
  }
  .fig-eyebrow {
    font-family: "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: #0055FF;
    margin-bottom: 4px;
  }
  .fig-title {
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #0F172A;
  }
  .fig-meta {
    font-family: "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
    font-weight: 600;
    color: #475569;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    padding: 5px 12px;
    border-radius: 999px;
  }
  .pill {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    white-space: nowrap;
  }
  .pill.blue { background: #EFF6FF; color: #0055FF; border: 1px solid #BFDBFE; }
  .pill.red { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
  .pill.green { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
  .pill.amber { background: #FFFBEB; color: #D97706; border: 1px solid #FDE68A; }
  .pill.slate { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }
  .fig-footer {
    margin-top: auto;
    padding-top: 10px;
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: #64748B;
  }
"""


def _wrap_html(width: int, height: int, extra_css: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
:root {{ --w: {width}px; --h: {height}px; }}
{COMMON_CSS}
{extra_css}
</style>
</head>
<body>
<div class="canvas">
{body_html}
</div>
</body>
</html>"""


def build_fig03_as_is_vs_to_be() -> Tuple[str, int, int]:
    w, h = 1600, 780
    extra_css = """
      .band {
        border-radius: 14px;
        padding: 18px 20px;
        border: 1.5px solid #E2E8F0;
      }
      .band.asis {
        background: #FFFBFB;
        border-color: #FECACA;
      }
      .band.tobe {
        background: #F8FAFF;
        border-color: #BFDBFE;
      }
      .band-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 14px;
      }
      .band-label {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 16px;
        font-weight: 800;
      }
      .band.asis .band-label { color: #991B1B; }
      .band.tobe .band-label { color: #003DB8; }
      .flow-row {
        display: flex;
        align-items: stretch;
        gap: 10px;
      }
      .step-card {
        flex: 1;
        background: #FFFFFF;
        border: 1.5px solid #E2E8F0;
        border-radius: 11px;
        padding: 14px 15px;
        display: flex;
        flex-direction: column;
        gap: 7px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
      }
      .band.asis .step-card.bottleneck { border-color: #FCA5A5; }
      .band.tobe .step-card.core { border-color: #93C5FD; }
      .band.tobe .step-card.verify { border-color: #6EE7B7; }
      .step-num {
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 11.5px;
        font-weight: 700;
      }
      .step-title {
        font-size: 15px;
        font-weight: 800;
        color: #0F172A;
        line-height: 1.3;
      }
      .step-desc {
        font-size: 12.5px;
        color: #475569;
        line-height: 1.5;
      }
      .step-metric {
        margin-top: auto;
        padding-top: 6px;
        border-top: 1px dashed #E2E8F0;
        font-size: 12px;
        font-weight: 700;
      }
      .arrow-col {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        flex-shrink: 0;
      }
      .divider-bar {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 14px;
        margin: 14px 0;
      }
      .divider-line {
        flex: 1;
        height: 1.5px;
        background: linear-gradient(90deg, transparent, #CBD5E1, transparent);
      }
      .transform-badge {
        background: #0055FF;
        color: #FFFFFF;
        font-size: 13px;
        font-weight: 800;
        padding: 6px 18px;
        border-radius: 999px;
        box-shadow: 0 4px 12px rgba(0, 85, 255, 0.22);
      }
    """
    arrow_red = '<div class="arrow-col"><svg width="22" height="22" viewBox="0 0 22 22"><path d="M2 11h15M12 6l6 5-6 5" fill="none" stroke="#DC2626" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
    arrow_blue = '<div class="arrow-col"><svg width="22" height="22" viewBox="0 0 22 22"><path d="M2 11h15M12 6l6 5-6 5" fill="none" stroke="#0055FF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    body = f"""
      <div class="fig-header">
        <div>
          <div class="fig-eyebrow">FIGURE 3-1 · WORKFLOW TRANSFORMATION</div>
          <div class="fig-title">기존 수작업 수주 사양 검토(As-Is) vs V-SPEC 협업 워크벤치(To-Be)</div>
        </div>
        <div class="fig-meta">ASPICE · ISO 26262 Human-in-the-Loop</div>
      </div>

      <div class="band asis">
        <div class="band-head">
          <div class="band-label">
            <span class="pill red">AS-IS</span>
            <span>기존 수작업 수주 사양 검토 프로세스 (3대 핵심 병목)</span>
          </div>
          <span class="pill red">문헌 기준 수작업 20~40분/건 · 휴먼 에러 위험</span>
        </div>
        <div class="flow-row">
          <div class="step-card" style="flex:0.82;background:#F8FAFC;">
            <span class="step-num" style="color:#475569;">INPUT</span>
            <div class="step-title">복수 고객사 CRS 입고</div>
            <div class="step-desc">PDF(AUTOSAR) · RST(오픈소스) · DOCX(한글 OEM) 이기종 문서가 한·영 혼재 형태로 다수 유입</div>
            <div class="step-metric" style="color:#475569;">비정형 포맷 · 수동 취합</div>
          </div>
          {arrow_red}
          <div class="step-card bottleneck">
            <span class="step-num" style="color:#DC2626;">병목 ①</span>
            <div class="step-title">60~80% 중복 항목 수기 대조</div>
            <div class="step-desc">기존 차종(v1)과 신규 수주(v2) 요구사항을 엔지니어가 행 단위로 전수 비교하며 변경점 색출</div>
            <div class="step-metric" style="color:#DC2626;">반복 대조 공수 과다 소모</div>
          </div>
          {arrow_red}
          <div class="step-card bottleneck">
            <span class="step-num" style="color:#DC2626;">병목 ②</span>
            <div class="step-title">문서 간 안전·수치 모순 누락</div>
            <div class="step-desc">경고 vs 차단 임계값 역전, 한글 OEM 규칙과 영문 표준 충돌이 분리된 문서에 흩어져 조기 발견 곤란</div>
            <div class="step-metric" style="color:#DC2626;">개발 후반 설계 변경 · 재작업 리스크</div>
          </div>
          {arrow_red}
          <div class="step-card bottleneck">
            <span class="step-num" style="color:#DC2626;">병목 ③</span>
            <div class="step-title">4종 사양서·RTM 반복 수기 작성</div>
            <div class="step-desc">SyRS·SRS·SyRTS·SRTS 및 양방향 추적표를 엑셀·워드에 수작업 복제하며 ID 오기·수치 누락 발생</div>
            <div class="step-metric" style="color:#DC2626;">추적성 단절 · ASPICE 감사 대응 지연</div>
          </div>
        </div>
      </div>

      <div class="divider-bar">
        <div class="divider-line"></div>
        <div class="transform-badge">▼ V-SPEC AI + 엔지니어 협업 워크벤치 전환 (Human-in-the-Loop) ▼</div>
        <div class="divider-line"></div>
      </div>

      <div class="band tobe">
        <div class="band-head">
          <div class="band-label">
            <span class="pill blue">TO-BE</span>
            <span>V-SPEC 4단계 자동 분석 · 검증 · 인라인 검수 파이프라인</span>
          </div>
          <span class="pill green">표본 5건 사람 검수 4.70분 실측 · ID 오류 0%</span>
        </div>
        <div class="flow-row">
          <div class="step-card" style="flex:0.78;background:#F8FAFC;">
            <span class="step-num" style="color:#0055FF;">PARSE</span>
            <div class="step-title">멀티포맷 표준 파서</div>
            <div class="step-desc">PDF·RST·DOCX를 14필드 RequirementCard로 자동 정규화 및 핵심 수치 추출</div>
            <div class="step-metric" style="color:#0055FF;">src/parser.py</div>
          </div>
          {arrow_blue}
          <div class="step-card core">
            <span class="step-num" style="color:#0055FF;">자동화 ①</span>
            <div class="step-title">SHA-256 해시 고속 스킵</div>
            <div class="step-desc">정규화 해시 완전 일치 항목을 LLM 호출 없이 1단계에서 즉시 필터링</div>
            <div class="step-metric" style="color:#0055FF;">해시 67.6% 스킵 · 총 75.2% 중복 제거</div>
          </div>
          {arrow_blue}
          <div class="step-card core">
            <span class="step-num" style="color:#0055FF;">자동화 ②</span>
            <div class="step-title">한·영 하이브리드 RAG 모순 검출</div>
            <div class="step-desc">BM25+임베딩 교차 검색으로 모순 검출, 고객 Q&A 초안 및 M1→M3 보류 자동 태깅</div>
            <div class="step-metric" style="color:#DC2626;">보류 자동 연계 · 외부 E2E 100%</div>
          </div>
          {arrow_blue}
          <div class="step-card verify">
            <span class="step-num" style="color:#059669;">자동화 ③</span>
            <div class="step-title">4종 사양서·RTM + 파이썬 검증기</div>
            <div class="step-desc">변경·신규 대상 SyRS·SRS·SyRTS·SRTS·RTM 초안 생성 후 실존 ID·수치 보존 자동 검증</div>
            <div class="step-metric" style="color:#059669;">ID 오류 0% · 수치 보존 100%</div>
          </div>
          {arrow_blue}
          <div class="step-card verify">
            <span class="step-num" style="color:#059669;">협업 ④</span>
            <div class="step-title">웹 인라인 검수 · 확정 & 산출</div>
            <div class="step-desc">엔지니어가 웹에서 직접 수정·DoD 확인 후 Word 4종(.docx) · 통합 Excel(.xlsx) 즉시 산출</div>
            <div class="step-metric" style="color:#059669;">표본 5건 4.70분 실측 완료</div>
          </div>
        </div>
      </div>

      <div class="fig-footer">
        <span>V-SPEC (V-Model Specification Engineering Copilot) · 최종 보고서 3장</span>
        <span>수치 근거: EV BMS 평가 기록(eval_metrics.json) · 외부 홀드아웃(external_holdout_metrics.json) · 사람 검수 실측(human_review_log.json)</span>
      </div>
    """
    return _wrap_html(w, h, extra_css, body), w, h


def build_fig04_system_architecture() -> Tuple[str, int, int]:
    w, h = 1600, 920
    extra_css = """
      .arch-grid {
        display: flex;
        flex-direction: column;
        gap: 12px;
        flex: 1;
      }
      .layer {
        display: grid;
        grid-template-columns: 168px 1fr;
        gap: 14px;
        align-items: stretch;
        background: #F8FAFC;
        border: 1.5px solid #E2E8F0;
        border-radius: 12px;
        padding: 12px 14px;
      }
      .layer.highlight {
        background: #F4F8FF;
        border-color: #93C5FD;
      }
      .layer-tag {
        display: flex;
        flex-direction: column;
        justify-content: center;
        border-right: 1.5px solid #E2E8F0;
        padding-right: 12px;
      }
      .layer-num {
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 700;
        color: #0055FF;
      }
      .layer-name {
        font-size: 14.5px;
        font-weight: 800;
        color: #0F172A;
        margin-top: 2px;
      }
      .layer-sub {
        font-size: 11.5px;
        color: #64748B;
        margin-top: 2px;
      }
      .boxes {
        display: grid;
        gap: 10px;
        align-items: stretch;
      }
      .boxes.c3 { grid-template-columns: repeat(3, 1fr); }
      .boxes.c2 { grid-template-columns: repeat(2, 1fr); }
      .boxes.c4 { grid-template-columns: repeat(4, 1fr); }
      .boxes.engine { grid-template-columns: 260px 1fr 200px; }
      .box {
        background: #FFFFFF;
        border: 1.5px solid #CBD5E1;
        border-radius: 9px;
        padding: 10px 12px;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .box.blue { border-color: #60A5FA; background: #FFFFFF; }
      .box.green { border-color: #6EE7B7; background: #FFFFFF; }
      .box.amber { border-color: #FCD34D; background: #FFFDF5; }
      .box-title {
        font-size: 13.5px;
        font-weight: 800;
        color: #0F172A;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
      }
      .box-file {
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 11px;
        color: #0055FF;
        font-weight: 600;
      }
      .box-desc {
        font-size: 12px;
        color: #475569;
        line-height: 1.45;
      }
      .sub-modules {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
      }
      .down-arrow {
        display: flex;
        justify-content: center;
        align-items: center;
        height: 12px;
        margin: -6px 0;
        z-index: 2;
      }
    """
    down_svg = '<div class="down-arrow"><svg width="24" height="16" viewBox="0 0 24 16"><path d="M12 1v12M7 9l5 5 5-5" fill="none" stroke="#0055FF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    body = f"""
      <div class="fig-header">
        <div>
          <div class="fig-eyebrow">FIGURE 4-1 · SYSTEM ARCHITECTURE</div>
          <div class="fig-title">V-SPEC 전체 시스템 아키텍처 및 데이터 흐름</div>
        </div>
        <div class="fig-meta">5-Layer Modular Pipeline · Python + Vercel Node.js ESM</div>
      </div>

      <div class="arch-grid">
        <!-- Layer 1 -->
        <div class="layer">
          <div class="layer-tag">
            <span class="layer-num">LAYER 01</span>
            <span class="layer-name">입력 계층</span>
            <span class="layer-sub">이기종 사양서</span>
          </div>
          <div class="boxes c3">
            <div class="box">
              <div class="box-title"><span>기존 차종 CRS (v1)</span><span class="pill slate">Baseline</span></div>
              <div class="box-desc">AUTOSAR PDF · foxBMS RST 등 기존 양산 기준 요구사양서</div>
            </div>
            <div class="box">
              <div class="box-title"><span>신규 수주 CRS (v2)</span><span class="pill blue">Target</span></div>
              <div class="box-desc">개정 표준 + 신규 OEM 한글 오버라이드 DOCX 요구사양서</div>
            </div>
            <div class="box">
              <div class="box-title"><span>사내 기준 템플릿</span><span class="pill slate">8열 표준</span></div>
              <div class="box-desc">BMS_SRS_v1.0.docx (기존 SRS 영향도 대조 및 양식 기준)</div>
            </div>
          </div>
        </div>
        {down_svg}

        <!-- Layer 2 -->
        <div class="layer">
          <div class="layer-tag">
            <span class="layer-num">LAYER 02</span>
            <span class="layer-name">파싱 · 전처리</span>
            <span class="layer-sub">정규화 · 해시</span>
          </div>
          <div class="boxes c3">
            <div class="box blue">
              <div class="box-title"><span>멀티포맷 문서 파서</span><span class="box-file">src/parser.py</span></div>
              <div class="box-desc">pypdf (AUTOSAR 블록) · RST 섹션 파서 · python-docx 표 파싱</div>
            </div>
            <div class="box blue">
              <div class="box-title"><span>14필드 표준 요구사항 카드</span><span class="pill blue">RequirementCard</span></div>
              <div class="box-desc">req_id · domain · title · description · asil · status · trace_refs 통일</div>
            </div>
            <div class="box blue">
              <div class="box-title"><span>SHA-256 해시 & 수치 추출</span><span class="pill green">결정론적 ₩0</span></div>
              <div class="box-desc">포맷 노이즈 정규화 SHA-256(16자리) + 전압/시간/ASIL/NRC 정규식 추출</div>
            </div>
          </div>
        </div>
        {down_svg}

        <!-- Layer 3 -->
        <div class="layer highlight">
          <div class="layer-tag">
            <span class="layer-num">LAYER 03</span>
            <span class="layer-name">핵심 AI 엔진 & RAG</span>
            <span class="layer-sub">모듈 A · B · C</span>
          </div>
          <div class="boxes engine">
            <div class="box blue">
              <div class="box-title"><span>경량 하이브리드 RAG</span></div>
              <div class="box-file">src/rag_store.py</div>
              <div class="box-desc">BM25 키워드 + NumPy float16(.npz) 벡터 교차 검색 ↔ 1단계 해시 필터(67.6% ₩0 스킵 · 총 75.2% 중복 제거)</div>
            </div>
            <div class="sub-modules">
              <div class="box blue">
                <div class="box-title"><span>모듈 A · 모순 검출</span></div>
                <div class="box-file">consistency_checker.py</div>
                <div class="box-desc">문서 간 수치·안전 충돌 검출 + 고객 Q&A 초안 + <strong>M1→M3 보류 태깅</strong></div>
              </div>
              <div class="box blue">
                <div class="box-title"><span>모듈 B · 변경 영향도</span></div>
                <div class="box-file">diff_analyzer.py</div>
                <div class="box-desc">1단계 해시 스킵 후 후보만 LLM 의미 Diff + 기준 SRS 수정/폐기 영향도</div>
              </div>
              <div class="box blue">
                <div class="box-title"><span>모듈 C · 사양서 생성</span></div>
                <div class="box-file">spec_generator.py</div>
                <div class="box-desc">변경·신규 대상 SyRS · SRS · SyRTS · SRTS + 양방향 RTM 일괄 생성</div>
              </div>
            </div>
            <div class="box amber">
              <div class="box-title"><span>로컬 영구 캐시</span></div>
              <div class="box-file">data/cache/</div>
              <div class="box-desc">프롬프트 해시 캐시 및 사전 스냅샷(0초 즉시 로드 · 재호출 ₩0)</div>
            </div>
          </div>
        </div>
        {down_svg}

        <!-- Layer 4 -->
        <div class="layer">
          <div class="layer-tag">
            <span class="layer-num">LAYER 04</span>
            <span class="layer-name">품질 검증 · 계측</span>
            <span class="layer-sub">환각 차단 · 실측</span>
          </div>
          <div class="boxes c2">
            <div class="box green">
              <div class="box-title"><span>자동 정합성 검증기</span><span class="box-file">src/validator.py</span></div>
              <div class="box-desc">실존 CRS/SyRS/SRS ID 참조 무결성(오류율 0%) · 추적 커버리지 100% · 본문/시험조건 핵심 수치 보존 검증</div>
            </div>
            <div class="box green">
              <div class="box-title"><span>사람 검수 · 편집률 계측</span><span class="box-file">src/review_metrics.py</span></div>
              <div class="box-desc">일시정지 차감 실측 타이머 · 수정 행/셀/문자 편집률 diff · DoD 5항목 체크 및 eval/human_review_log.json 누적</div>
            </div>
          </div>
        </div>
        {down_svg}

        <!-- Layer 5 -->
        <div class="layer">
          <div class="layer-tag">
            <span class="layer-num">LAYER 05</span>
            <span class="layer-name">웹 워크벤치 & 배포</span>
            <span class="layer-sub">상용 SaaS · 로컬</span>
          </div>
          <div class="boxes c4">
            <div class="box blue">
              <div class="box-title"><span>Vercel 독립 웹앱</span><span class="box-file">public/</span></div>
              <div class="box-desc">3D 분해 ECU · 모순 SVG 연결선 · 관계 탐색기 · RTM 추적표 · 4종 .docx/.xlsx</div>
            </div>
            <div class="box blue">
              <div class="box-title"><span>Node.js 서버리스 API</span><span class="box-file">api/*.mjs</span></div>
              <div class="box-desc">analyze.mjs · health.mjs (모델 화이트리스트 · 30건 상한 · 60초 타임아웃)</div>
            </div>
            <div class="box">
              <div class="box-title"><span>단독 오프라인 HTML</span><span class="pill green">1.39 MB</span></div>
              <div class="box-desc">bundle_standalone.py — 서버 없이 더블클릭 100% 동작 (WebP base64 인라인)</div>
            </div>
            <div class="box">
              <div class="box-title"><span>Python · Streamlit</span><span class="box-file">app.py · exporter.py</span></div>
              <div class="box-desc">기존 프로토타입 대시보드 및 python-docx 4종 + openpyxl RTM 생성기 유지</div>
            </div>
          </div>
        </div>
      </div>

      <div class="fig-footer">
        <span>V-SPEC (V-Model Specification Engineering Copilot) · 최종 보고서 4장</span>
        <span>모든 모듈 경계는 읽기 전용 동결 원칙과 JSON 표준 스키마(bms_snapshot ≡ /api/analyze)로 결합</span>
      </div>
    """
    return _wrap_html(w, h, extra_css, body), w, h


def build_fig04_paseo_orchestration() -> Tuple[str, int, int]:
    w, h = 1600, 740
    extra_css = """
      .loop-wrap {
        background: #F8FAFC;
        border: 1.5px solid #E2E8F0;
        border-radius: 14px;
        padding: 20px 22px 16px;
        margin-bottom: 18px;
      }
      .loop-row {
        display: flex;
        align-items: stretch;
        gap: 12px;
      }
      .role-card {
        flex: 1;
        background: #FFFFFF;
        border: 1.5px solid #CBD5E1;
        border-radius: 12px;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 8px;
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
      }
      .role-card.r1 { border-top: 4px solid #0F172A; }
      .role-card.r2 { border-top: 4px solid #0055FF; }
      .role-card.r3 { border-top: 4px solid #3285FF; }
      .role-card.r4 { border-top: 4px solid #059669; }
      .role-step {
        display: flex;
        align-items: center;
        justify-content: space-between;
      }
      .role-num {
        width: 28px;
        height: 28px;
        border-radius: 50%;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 13px;
        font-weight: 800;
        color: #FFFFFF;
      }
      .r1 .role-num { background: #0F172A; }
      .r2 .role-num { background: #0055FF; }
      .r3 .role-num { background: #3285FF; }
      .r4 .role-num { background: #059669; }
      .role-title {
        font-size: 16px;
        font-weight: 800;
        color: #0F172A;
      }
      .role-list {
        list-style: none;
        display: flex;
        flex-direction: column;
        gap: 5px;
        font-size: 12.5px;
        color: #475569;
        line-height: 1.45;
      }
      .role-list li::before {
        content: "• ";
        color: #0055FF;
        font-weight: 800;
      }
      .arrow-mid {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        flex-shrink: 0;
      }
      .feedback-strip {
        margin-top: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        padding: 7px 14px;
        border-radius: 9px;
        background: #FEF2F2;
        border: 1px dashed #FCA5A5;
        font-size: 12.5px;
        font-weight: 700;
        color: #B91C1C;
      }
      .controls-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
      }
      .controls-title {
        font-size: 15.5px;
        font-weight: 800;
        color: #0F172A;
      }
      .controls-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 10px;
      }
      .ctrl-chip {
        background: #FFFFFF;
        border: 1.5px solid #E2E8F0;
        border-left: 4px solid #0055FF;
        border-radius: 9px;
        padding: 11px 13px;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .ctrl-chip-top {
        display: flex;
        align-items: center;
        gap: 7px;
        font-size: 13px;
        font-weight: 800;
        color: #0F172A;
      }
      .ctrl-idx {
        font-family: "JetBrains Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 700;
        color: #0055FF;
        background: #EFF6FF;
        padding: 1px 6px;
        border-radius: 5px;
      }
      .ctrl-desc {
        font-size: 11.8px;
        color: #475569;
        line-height: 1.4;
      }
    """
    arrow_svg = '<div class="arrow-mid"><svg width="22" height="22" viewBox="0 0 22 22"><path d="M2 11h15M12 6l6 5-6 5" fill="none" stroke="#0055FF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    controls = [
        ("01", "허용 파일 화이트리스트", "작업별 생성·수정 가능 파일 경로를 명시하고 범위 외 편집 원천 차단"),
        ("02", "핵심 6파일 동결", "검증 완료된 rag·checker·diff·spec·validator·llm_client 엔진 보호"),
        ("03", "API 예산 · 비용 가드", "누적 ₩500 한도, 허용 모델 고정, 오프라인 검증(₩0) 우선 원칙"),
        ("04", "정량 완료 조건 (DoD)", "재현율·오류율 0%·해상도·콘솔 에러 0건 등 객관적 통과 기준 명시"),
        ("05", "시크릿 · 키 노출 금지", ".env 실제 키 출력·코드 하드코딩·로그 기록 전면 금지"),
        ("06", "2역할 교차 감사", "구현 워커(Codex/Neon)와 독립 감사·총괄 검증 역할을 엄격 분리"),
        ("07", "실행 · 4해상도 검증", "py_compile·HTTP 스모크·헤드리스 Chrome 4해상도 DOM/에러 점검"),
        ("08", "브랜치 격리 · 조건부 커밋", "워커 커밋/푸시 금지, 총괄 최종 감사 통과 시에만 작업 브랜치 반영"),
    ]

    body = f"""
      <div class="fig-header">
        <div>
          <div class="fig-eyebrow">FIGURE 4-2 · AI GOVERNANCE &amp; ORCHESTRATION</div>
          <div class="fig-title">생성형 AI 작업지시서 8대 통제 및 2역할 교차 검증 오케스트레이션</div>
        </div>
        <div class="fig-meta">Paseo Multi-Agent Governance Loop</div>
      </div>

      <div class="loop-wrap">
        <div class="loop-row">
          <div class="role-card r1">
            <div class="role-step">
              <span class="role-num">1</span>
              <span class="pill slate">최종 의사결정</span>
            </div>
            <div class="role-title">① 학생 (Project Owner)</div>
            <ul class="role-list">
              <li>과제 목표 · 실무 요구사항 정의</li>
              <li>API 예산 한도(₩500) 설정</li>
              <li>단계별 설계·결과물 최종 승인</li>
            </ul>
          </div>
          {arrow_svg}
          <div class="role-card r2">
            <div class="role-step">
              <span class="role-num">2</span>
              <span class="pill blue">설계 · 통제</span>
            </div>
            <div class="role-title">② 총괄 아키텍트</div>
            <ul class="role-list">
              <li>작업지시서 작성 (허용 파일 · 동결 6파일)</li>
              <li>비용 가드(₩0 오프라인 검증) 지정</li>
              <li>정량 완료 조건(DoD) 및 인터페이스 계약</li>
            </ul>
          </div>
          {arrow_svg}
          <div class="role-card r3">
            <div class="role-step">
              <span class="role-num">3</span>
              <span class="pill blue">Codex / Gemini 4 Neon medium</span>
            </div>
            <div class="role-title">③ Paseo 구현 · 감사 워커</div>
            <ul class="role-list">
              <li>허용 파일 범위 내 병렬/단계 구현</li>
              <li>오프라인 단위 검증 &amp; 문법 체크</li>
              <li>독립 팩트체크 및 수치 교차 감사</li>
            </ul>
          </div>
          {arrow_svg}
          <div class="role-card r4">
            <div class="role-step">
              <span class="role-num">4</span>
              <span class="pill green">최종 게이트</span>
            </div>
            <div class="role-title">④ 총괄 최종 감사 &amp; Git 반영</div>
            <ul class="role-list">
              <li>git diff 범위 검증 &amp; 실제 실행 확인</li>
              <li>브라우저 4해상도 렌더링·콘솔 0에러 확인</li>
              <li>통과 시에만 작업 브랜치 커밋 반영</li>
            </ul>
          </div>
        </div>
        <div class="feedback-strip">
          <span>↺ 품질·범위 기준 미달 시 커밋 차단 → 총괄 아키텍트가 수정 지시서를 재발행하여 Paseo 워커 재작업 수행 (Closed-Loop Quality Gate)</span>
        </div>
      </div>

      <div class="controls-head">
        <div class="controls-title">작업지시서 8대 통제 요소 (8-Point Engineering Control Matrix)</div>
        <span class="pill blue">모든 위임 작업에 필수 적용</span>
      </div>
      <div class="controls-grid">
        {"".join(
            f'<div class="ctrl-chip"><div class="ctrl-chip-top"><span class="ctrl-idx">{idx}</span><span>{title}</span></div><div class="ctrl-desc">{desc}</div></div>'
            for idx, title, desc in controls
        )}
      </div>

      <div class="fig-footer">
        <span>V-SPEC (V-Model Specification Engineering Copilot) · 최종 보고서 4장</span>
        <span>환각·범위 이탈·과금 폭주·시크릿 유출을 구조적으로 차단하는 멀티에이전트 협업 체계</span>
      </div>
    """
    return _wrap_html(w, h, extra_css, body), w, h


def _find_chrome() -> Path:
    for p in CHROME_CANDIDATES:
        if p.is_file():
            return p
    raise FileNotFoundError("Chrome/Edge 실행 파일을 찾을 수 없습니다.")


def _read_png_dimensions(png_path: Path) -> Tuple[int, int]:
    header = png_path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"유효한 PNG 파일이 아닙니다: {png_path}")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def render_html_to_png(chrome: Path, html: str, width: int, height: int, out_path: Path) -> Tuple[int, int, int]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vspec_fig_") as tmpdir:
        html_path = Path(tmpdir) / "figure.html"
        html_path.write_text(html, encoding="utf-8")
        file_url = html_path.resolve().as_uri()
        cmd = [
            str(chrome),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={out_path.resolve()}",
            file_url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode != 0 or not out_path.is_file():
            raise RuntimeError(f"Chrome 렌더링 실패 ({out_path.name}): {res.stderr[:400]}")

    pw, ph = _read_png_dimensions(out_path)
    size = out_path.stat().st_size
    return pw, ph, size


def main() -> None:
    chrome = _find_chrome()
    specs = [
        ("fig03_as_is_vs_to_be.png", build_fig03_as_is_vs_to_be),
        ("fig04_system_architecture.png", build_fig04_system_architecture),
        ("fig04_paseo_orchestration.png", build_fig04_paseo_orchestration),
    ]
    for filename, builder in specs:
        html, w, h = builder()
        out_path = ASSETS_DIR / filename
        pw, ph, size = render_html_to_png(chrome, html, w, h, out_path)
        print(f"[OK] {out_path} -> {pw}x{ph}px ({size:,} bytes / {size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
