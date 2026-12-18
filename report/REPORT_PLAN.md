# V-SPEC 기말 프로젝트 최종 결과보고서 작성 마스터 계획 (`REPORT_PLAN`)

> **제출 마감**: 2026-12-20(일) 23:59  
> **제출물 ①**: 프로젝트 보고서 PDF 1부 → `inu.fact@gmail.com`  
> **제출물 ②**: 바이브코딩 결과물 (`https://v-spec.streamlit.app`) → 패들렛 게시 (학번 · 이름 · 주제 명시)  
> **작성 기준 브랜치**: `docs/final-report` (`main` `b2238cf` 기반)  
> **시간 실측 전략**: **A안 채택** — 이미 실측 완료된 5건 사람 검수 로그(`eval/human_review_log.json`, 4.70분) + 증거 수준 분리 및 투명한 분석 가정(20~40분/건) 병기

---

## 1. 보고서를 관통하는 핵심 메시지

> **"생성형 AI가 작성한 자동차 제어기 사양서를 얼마나 신뢰할 수 있는지 검증하고, 실제 외부 공식 문서에서 발견한 실패(파서 59건 누락 · RAG E2E 16.67%)를 분석하여 제한된 비용(₩500 예산 · 누적 약 ₩314) 안에서 개선·재검증하며, 최종적으로 사람이 직접 검토·수정할 수 있는 업무 지원 시스템 `V-SPEC`을 구축하였다."**

- **"100% 달성 자랑" 중심이 아니라 "실패 발견 → 원인 분석 → 통제된 개선 → 재검증 → 한계 인정"**의 엔지니어링 의사결정 과정을 핵심 서사로 삼는다.

---

## 2. 사용자 · Gemini · Codex(GPT) 협업 방식

보고서 제작에도 프로젝트 개발과 동일한 **역할 분리 + 교차 검증(Cross-Audit)** 체계를 적용한다.

| 담당 | 역할 | 구체적 산출물 및 책임 |
| :--- | :--- | :--- |
| **👤 학생 (사용자)** | 최종 의사결정 · 내용 승인 | 각 장 계획·초안 확인, 본인 문제의식/소감·개인정보(학과·학번·성명) 확정, 최종 PDF 검토 및 제출 |
| **💎 Gemini 4 Neon (총괄 편집장)** | 설계 · 서사 통합 · 장별 집필 | `report/REPORT_PLAN.md` 수립, 기존 문서 + 12/17~12/18 대화·실측을 통합해 장별 초안(`report/chapters/*.md`) 순차 집필, Codex 지적 반영, 최종 품질 책임 |
| **🤖 Codex `gpt-6.3-astra (medium)` (팩트체커 · 빌드 엔지니어)** | 증거 추출 · 수치 교차 감사 · 빌드 자동화 | ① 집필 전: 원본 PDF/JSON/코드에서 정확한 원문 인용구·수치·코드 스니펫 및 차트 PNG 추출 (`report/evidence_pack.json`, `report/assets/*.png`)<br/>② 장별 집필 후: 각 장 초안을 실제 소스코드·Git 커밋·JSON 원본과 1:1 대조해 **수치 오기 · 과장 표현 · 출처 불일치 0건** 감사<br/>③ 최종 단계: 검증된 장별 마크다운을 제출용 Word(`.docx`) / PDF로 조립하는 빌드 스크립트 구현·검증 |

### 장별 반복 작성 루프 (1개 장 = 1사이클)
```text
[1] Gemini: 해당 장 초안 작성 (report/chapters/ch0X_*.md)
       ↓
[2] Codex (Paseo 위임): 소스코드 · Git · eval/*.json 대조 팩트체크 + 과장 표현 감사
       ↓
[3] Gemini: 감사 지적 사항 반영 (수치·표현 교정)
       ↓
[4] 사용자: 해당 장 내용 확인 및 승인 → 다음 장으로 이동
```

---

## 3. 보고서 전체 목차 및 페이지 배분 (권장 총 ~24p)

| 구분 | 파일명 (`report/chapters/`) | 목차명 (공지 필수 항목 준수) | 권장 분량 | 핵심 재사용 자료 |
| :--- | :--- | :--- | :---: | :--- |
| **표지 · 요약** | `ch00_cover_and_toc.md` | 표지 · 목차 · 핵심 성과 한눈에 보기 | 2p | 배포 URL · GitHub · Notion 링크 |
| **1장** | `ch01_topic_and_background.md` | **선정 주제 및 선정 배경** | 1~1.5p | `REQUIREMENTS_OVERVIEW.md`, `STEP1_2_PROJECT_MANUAL.md` 1장 |
| **2장** | `ch02_prior_research.md` | **사전 자료조사 (2페이지 이상)** | 3p | `docs_analysis.md`, `REQUIREMENTS_OVERVIEW.md` 3장, `data/holdout_external/SOURCES.md` |
| **3장** | `ch03_problem_and_goals.md` | **주제 재구성 및 프로젝트 목표** | 2p | `PROJECT_GUIDELINE.md` 2장, `STEP1_2_PROJECT_MANUAL.md` 1.3~2장 |
| **4장** | `ch04_poc_and_work_orders.md` | **PoC 문서 및 AI 작업지시서** | 3p | `PROJECT_GUIDELINE.md` 3~4장, `STEP1_2_PROJECT_MANUAL.md` 3장, 12/18 Paseo 지침 |
| **5장** | `ch05_implementation_and_iteration.md` | **결과물 구현 및 개선 과정** *(핵심)* | **5p** | `DEV_LOG.md` (Step 1~6.7), `eval/*_report.md`, 실제 코드 Diff & PDF 원문 증거 |
| **6장** | `ch06_final_results_and_review.md` | **최종 결과 및 결과물 검토** | 3~3.5p | `eval/external_holdout_report.md`, `eval/human_review_log.json`, 웹 캡처 + Altair 4종 PNG + Watchdog 1건 데모 |
| **7장 (부록)** | `ch07_ai_prompt_appendix.md` | **생성형 AI 프롬프트 사용 내역 (부록)** | 4p | 공지 지정 6열 표 + 학생·AI 역할 분담표 + 노션 전체 원문 공유 링크 |
| **참고자료** | `ch08_references.md` | **참고자료 및 제출 링크 정리** | 1p | AUTOSAR · foxBMS · RIT-EVT 공식 URL, SHA-256, GitHub, Streamlit Cloud, Notion |

---

## 4. 장별 상세 작성 설계 (무엇을 넣고, 무엇을 주의할 것인가)

### 0장. 표지 · 목차 · 요약 (`ch00_cover_and_toc.md`)
- 프로젝트 제목: **V-SPEC — 고객요구사양서(CRS) 기반 자동차 제어기 사양서 자동 검토·작성 AI 워크벤치**
- 제출자 정보: `[학과] / [학번] / [이름]` (사용자 확인 후 채움)
- 핵심 링크 3종: 라이브 웹 앱(`https://v-spec.streamlit.app`), GitHub 저장소(`https://github.com/cylee4377/V-SPEC`), 전체 AI 대화 노션 아카이브(`https://app.notion.com/p/V-SPEC-AI-Neon-Carbon-4394e507ea49816bad2ac54f4cee5044`)
- 1페이지 Executive Summary: 문제 → 해결 → 핵심 실측(외부 AUTOSAR Before `16.67%` → After `100.0%`, 누적 약 ₩314, 사람 검수 5건 4.70분)

### 1장. 선정 주제 및 선정 배경 (`ch01_topic_and_background.md`)
- [현업 PoC 과제 후보 15선] **15번 과제** 원문 해석 및 EV 고전압 BMS 도메인 선정 이유
- 현업 As-Is 3대 병목: ① 60~80% 중복 CRS 반복 검토, ② 복수 문서 간 안전·타이밍 모순(후반 재작업 비용), ③ 4종 사양서(`SyRS·SRS·SyRTS·SRTS`) 및 양방향 `RTM` 반복 수작업·오기 위험
- 단순 Diff/키워드 검색의 한계 vs LLM + 하이브리드 RAG + 프로그램적 검증기 결합 필요성

### 2장. 사전 자료조사 (`ch02_prior_research.md` — **필수 2페이지 이상 → 3페이지**)
- **2.1 자동차 제어기 V-모델 및 요구사항 공학 체계**: `CRS → SyRS → SRS → SyRTS/SRTS` + `RTM`, ISO 26262(ASIL) 및 ASPICE 양방향 추적성
- **2.2 수집한 공개 공식 표준·오픈소스 입력 자료 분석 및 출처·신뢰성 검토**:
  - 1차 개발·검증용 4권: `AUTOSAR Classic R21-11/R23-11 CAN`, `AUTOSAR Foundation Diagnostics`, `Fraunhofer foxBMS 2`, `RIT-EVT EV BMS`
  - 2차 외부 일반화 검증용 6권(3쌍): 개발에 사용하지 않은 별도 AUTOSAR 모듈(`Ethernet`, `ModeManagement`, `WatchdogDriver`, `R21-11 ↔ R23-11`) — 공식 URL 및 SHA-256 출처 정리
  - *"공통 표준 + 제어기 고유 사양 + 고객사 추가 사양"* 3계층이 실제 완성차 수주 환경의 다층 문서 구조를 어떻게 모사하는지 설명
- **2.3 15번 과제 5대 영역(`BSW · CAN · 경고등 · 진단 · Failsafe`) 통합 매핑표**
- **2.4 기존 도구(`IBM DOORS`, `Polarion`, 일반 Diff 도구) 대비 본 PoC의 위치와 적용 범위**

### 3장. 주제 재구성 및 프로젝트 목표 (`ch03_problem_and_goals.md`)
- **In-Scope vs Out-of-Scope** 경계 정의 (200~300권/DOORS 실시간 연동은 본과제 확장으로 분리, PoC는 355건+314건 실규모 문서 및 웹 워크벤치로 핵심 효용 검증)
- **3대 핵심 모듈 + 검증기 책임 경계 고정**: 모듈 A(v2 내부 모순 + Q&A + `M1→M3` 보류 연동), 모듈 B(1단계 해시 스킵 + 2단계 의미 Diff + `MODIFIED/DELETED` SRS 영향도), 모듈 C(4종 사양서 + RTM + 화면 인라인 수정), 검증기(ID 오류 0% · 수치 보존)
- **목표 KPI 표**: 품질 KPI 6개 + 업무 효율성 KPI 1개로 정확히 구분 표기
- **최종 산출물 정의**: 서버 구동 없이 즉시 실행 가능한 웹 앱(`https://v-spec.streamlit.app`) + Word 4종(`.docx`) + 7시트 통합 Excel(`.xlsx`)

### 4장. PoC 문서 및 AI 작업지시서 (`ch04_poc_and_work_orders.md`)
- **4.1 시스템 아키텍처 및 기술 스택 결정 근거**:
  - 전체 파이프라인 흐름도 + 표준 데이터 스키마(`RequirementCard`) + 사내 기준 템플릿(`BMS_SRS_v1.0.docx` 8열)
  - `ChromaDB` 배포 충돌 회피 → `BM25 + NumPy float16 .npz` 경량 하이브리드 RAG 채택 이유, `google-genai` JSON Structured Output 및 로컬 캐시 설계
- **4.2 생성형 AI 작업지시서의 구조화 및 품질 통제 전략** *(Codex 리뷰 반영 핵심 섹션)*:
  - 1차 구현(Zero-Leakage 일반 엔지니어링 검토 프롬프트) → 2차 고도화(Paseo 2역할 오케스트레이션 작업지시서) 진화
  - **8대 작업지시 통제 요소 표**: 목표 명시 · 수정 파일 제한 · 동결 파일 지정 · API 비용 상한(₩500) · 완료 조건 수치화 · 독립 리뷰 · 회귀 테스트 · 커밋 승인 분리
  - **실제 사용한 작업지시서 원문 발췌 2건** (① 외부 AUTOSAR 공식 PDF 수집·검증 지시, ② Zero-Leakage RAG 우선순위 일반화 지시)

### 5장. 결과물 구현 및 개선 과정 (`ch05_implementation_and_iteration.md` — **핵심 5페이지**)
- **5.1 [1p] 1차 구현 및 초기 파싱·구조 결함 해결 (12/01)**:
  - 3종 포맷(PDF·RST·DOCX) 통합 파서 구현 및 초기 트러블슈팅 3건(TOC 과매칭, XML 중복, 슬러그 절단)
  - `BMS_SRS_v1.0.docx` v1.2 정합성 보강 및 1단계 해시 스킵(75.2% 중복 제거)
- **5.2 [2p] 모듈 A 5단계 튜닝(Ablation) 및 독립 AI 감사 (`Gemini 4 Carbon`, 12/01~12/02)**:
  - 재현율 `38.5% → 53.9% → 61.5% → 76.9% → 100.0%` 5단계 개선 과정 + **5단계 튜닝 그래프 이미지**
  - 독립 교차 감사로 발견·수정한 결함 5건(라운드 로빈 균등 쿼터, 일반 ECU ID 해제, `.npz` 90% 경량화, HTML 이스케이프, VCU 7건 실시간 체험)
- **5.3 [3p] 교수님 1차 피드백 5항목 분석 및 1:1 개선 대응 (12/17~12/18)**:
  - 교수님 피드백 5문장 ↔ 대응 구현 1:1 매핑표
  - **UI 전면 개선**: 영문 메뉴 한글화, 첫 화면 대형 홍보 숫자 제거 + `사양 검토 실행` 최상단 배치, 시그니처 V-모델 그래픽만 1.3배 슬림 다크 헤더로 복원(홍보 숫자 0개)
  - **합성 EV OBC(29건) 한계 자기 비판**: 왜 OBC 100%/90.9%에서 멈추지 않고 별도 AUTOSAR 공식 문서 6권을 추가했는지 (포맷·작성자·규모 편향 비교표: BMS vs OBC vs 외부 AUTOSAR)
- **5.4 [4p] 실제 공식 AUTOSAR PDF 투입 시 발견한 파서 59건 누락 & 평가 스크립트 결함 차단**:
  - **실패 증거 ① (파서)**: `AUTOSAR_SRS_ModeManagement.pdf` (R21-11) 원문의 `[2]`, `[4]` 문헌 인용 때문에 59건 누락 → 59건 가짜 `ADDED` 발생 (`79 → 138건` 복구, 정규식 1줄 전후 코드 비교 + 기존 662건 100% 회귀 테스트)
  - **실패 증거 ② (검증 도구 리뷰)**: 유료 API 호출 전 코드 리뷰로 `run_external_holdout_eval.py`의 `.env` 로드 차단 · `use_cache=False` · 부분 누락 크래시 결함을 사전 차단하고 Mock 검증 통과
- **5.5 [5p] 판별기 100% vs 시스템 E2E 16.67% 병목 발견 · 1줄 일반화 · 비용 통제 (★최고 하이라이트)**:
  - 동결 6개 파일(`git diff` 0줄) + 정답지 선(先) 커밋(`2c61ee4`) 블라인드 실행 결과: Track 1 Diff `99.37%` · 정상 오탐 `0.00%`, Track 2 **판별기 단독 `100% (6/6)` vs E2E `16.67% (1/6)`**
  - 원인 코드(`_LARGE_STD_PREFIXES` CAN/Diag 하드코딩) → 개선 코드(`doc_counts >= 50 or rid.startswith(("SRS_", "RS_"))` 1줄 일반화) 전후 비교
  - After 재측정: **RAG 포함률 `16.67% → 100.0%`, E2E `16.67% → 100.0% (6/6, 음성 오탐 0건)`** + **Before/After Altair 그래프** + 기존 EV BMS 355건·OBC 29건 100% 회귀 유지
  - **비용 통제 아키텍처**: 예산 ₩500 상한 · `gemini-4-neon` 차단 · 최대 `gemini-4-hydrogen` · `--dry-run` 사전 견적(₩483.07) · 캐시 재사용 → **1차 약 ₩202 + 2차 ₩112 = 누적 약 ₩314 (예산 대비 62.8%)**

### 6장. 최종 결과 및 결과물 검토 (`ch06_final_results_and_review.md`)
- **6.1 End-to-End 실전 데모 사례 1건 (Watchdog `SRS_Wdg_12106 ↔ OEM-GW-007`)** *(Codex 리뷰 반영)*:
  - 실제 `external_holdout_metrics.json`에 기록된 원문 입력 → 한-영 의미 검색 → 모순 판정 근거 → 고객사 Q&A 초안 → 사양서 보류 연계까지 1페이지 워크스루
- **6.2 3개 데이터셋 정량 성과 비교표 + 도메인 비교 Altair 그래프**:
  - EV BMS(355건) · EV OBC(29건) · 외부 AUTOSAR Track 1(314건) & Track 2(공식 314 + 평가용 OEM 12 = 326건) 정량 비교 및 정확한 표본 범위 명시
- **6.3 사람 검수·수정 시간 실측 분석 + 투입 시간 수평 누적 막대 그래프**:
  - **증거 수준 분리표**: 직접 실측(`4.70분`, 수정 셀 `9.84%`, 문자 편집률 `4.28%`) vs 비례 배분(`AI 8.216초`) vs 분석 가정(`수작업 20~40분/건` → 예상 절감률 `95.2~97.6%`)
  - 수작업 대조군 부재 및 단일 검수자(N=1) 파일럿 한계 투명 서술
- **6.4 최종 웹 워크벤치 시연 화면 구성 (`https://v-spec.streamlit.app`, 커밋 `b2238cf`)**:
  - 슬림 다크 V-모델 첫 화면 · 모순 Q&A · Diff 영향도 · 4종 사양서 인라인 편집 & 타이머 · 5번째 탭 Altair 4종 캡처 배치 영역
- **6.5 객관적 한계 및 본과제 확장 방향**:
  - Track 2 동일 외부 세트 재측정 한계(완전 신규 제3 외부 세트 검증 필요), `validator.py` 비수치 기술 코드 통합, 한-영 사전 도메인 일반화, 수작업 대조군 실험(N≥5), 사내 ALM/DB 연동

### 7장. 생성형 AI 프롬프트 사용 내역 (부록, `ch07_ai_prompt_appendix.md`)
- **7.1 사용 AI 도구·모델 및 학생 vs AI 역할 분담표** (`Gemini 4 Neon`, `Gemini 4 Carbon`, `Codex gpt-6.3-astra medium`, `Gemini 4 Hydrogen`, `Gemini 3.8 Flash` 구분)
- **7.2 공지 지정 6열 프롬프트 사용 내역 표** (8~10개 핵심 의사결정·개선 프롬프트 원문 수록):
  `| 순번 | 수행 단계 | 사용 AI 및 모델 | 실제 입력 프롬프트 | AI 응답 요약 | 검토 및 개선 사항 |`
- **7.3 전체 AI 대화 내역 공유 링크 및 접근성 검증 체크**:
  - 노션 통합 아카이브 링크(`https://app.notion.com/p/V-SPEC-AI-Neon-Carbon-4394e507ea49816bad2ac54f4cee5044` — `Neon 메인` + `Carbon 리뷰` + `Paseo 2역할 [Neon 총괄 + Codex 워커]` 전 기간 무삭제 원문)
  - 제출 전 시크릿 창 비로그인 열람 & 민감정보 0건 확인 체크박스

### 8장. 참고자료 (`ch08_references.md`)
- 공식 표준·오픈소스 문서 출처 및 URL/버전/SHA-256 목록
- 프로젝트 산출물 링크 (웹 배포, GitHub 저장소, Notion 전체 대화 아카이브, 패들렛 제출 정보)

---

## 5. 보고서 전체에 적용할 과장 표현 방지 가드레일 (Codex 팩트체크 기준)

모든 장 집필 및 Codex 감사 시 아래 표현 규칙을 강제 준수한다.

| 금지 표현 (과장 위험) | 의무 대체 표현 (정확·객관) |
| :--- | :--- |
| 기존과 100% 무관한 공식 문서 | 개발에 사용하지 않은 별도 AUTOSAR 모듈의 공식 문서 |
| 실제 완성차 수주 구조와 동일 | 실제 수주 환경의 다층 문서 구조를 모사 |
| 실제 외부 공식 문서 326건 | 공식 AUTOSAR 문서 314건 + 평가용 한국어 OEM 요구사항 12건 |
| 모든 모순 100% 검출 | 326건 평가 환경에서 사전 정의한 양성 모순 6쌍 전부 검출 (음성 오탐 0건) |
| 실측 시간 95.2~97.6% 단축 | 수작업 기준 가정(20~40분/건) 대비 예상 절감률 95.2~97.6% |
| 복잡한 사양서 70~85% 단축 | *(근거 없는 추정 수치 삭제 — 추가 실험 필요로 서술)* |
| 실측 비용 ₩314 | 일부 임베딩 추정치를 포함한 누적 비용 약 ₩314 |
| 6대 KPI | 품질 KPI 6개 + 업무 효율성 KPI 1개 |
| 산업 현장 적용 검증 완료 | 공개 자료 기반 PoC 수준의 적용 가능성 확인 |

---

## 6. 순차 실행 로드맵 (하나씩 확인하며 진행)

- [ ] **Phase 0 (준비 — Codex 위임)**: 증거 팩 추출 (`report/evidence_pack.json`: Watchdog 실제 모순 판정/Q&A 원문, ModeManagement `[2]` PDF 원문 발췌, 모든 JSON 정확 수치) + Altair 차트 4장 고해상도 PNG 생성 (`report/assets/*.png`)
- [ ] **Phase 1**: 표지·요약(`ch00`) + 1장(`ch01`) + 2장 사전 자료조사(`ch02`, 3p) 집필 → Codex 교차 감사 → 사용자 확인
- [ ] **Phase 2**: 3장 주제 재구성·목표(`ch03`) + 4장 PoC 문서·AI 작업지시서(`ch04`) 집필 → Codex 교차 감사 → 사용자 확인
- [ ] **Phase 3**: 5장 결과물 구현 및 개선 과정(`ch05`, 5p 핵심!) 집필 → Codex 교차 감사 → 사용자 확인
- [ ] **Phase 4**: 6장 최종 결과·검토(`ch06`, Watchdog 데모 + 시간 실측 + 웹 캡처 배치) 집필 → Codex 교차 감사 → 사용자 확인
- [ ] **Phase 5**: 7장 프롬프트 부록(`ch07`, 6열 표 + 역할 분담표 + 노션 링크) + 8장 참고자료(`ch08`) 집필 → Codex 교차 감사 → 사용자 확인
- [ ] **Phase 6 (최종 빌드)**: 검증된 `ch00`~`ch08` + 차트 PNG + 웹 캡처 통합 → 제출용 Word(`.docx`) & PDF(`V-SPEC_최종_결과보고서.pdf`) 생성 → 최종 검수 & 패들렛 게시 텍스트 제공
