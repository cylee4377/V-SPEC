# BMS 고객요구사양서(CRS) 기반 사양서 자동 검토·작성 PoC 진행 가이드라인 (v3.0)

> **기준 과제**: [인공지능이해 현업 PoC 과제 후보 15선] **15번 — 고객요구사양서(CRS) 기반 사양서 자동 검토·작성** (유형: ③ LLM·RAG·에이전트형)  
> **대상 도메인**: 전기차 고전압 배터리 관리 시스템 (EV High-Voltage BMS ECU)  
> **수행 형태 / 마감일**: 개인 프로젝트 / 최종 마감 **2026-12-20** (조기 완료 목표: **12/12**, 약 10~12일 집중 스프린트)  
> **LLM / 배포 환경**: **Gemini API (`google-genai`)** + **Streamlit Community Cloud** (무료 웹 배포)  
> **개정 이력**:
> - v2.0 (2026-12-01): 불일치 표본 확대(12~15건 + 비충돌 10~12건), 모듈 경계 분리, KPI 정교화, 일정표 추가
> - **v3.0 (2026-12-01)**: 실제 공식 문서 구버전(`v1_baseline`) vs 신버전(`v2_new`) 체계 동기화, PDF/RST/DOCX 통합 파서 명세, 원문 보존형 OEM 추가 CRS 충돌 전략, `M1→M3` 보류 태깅 연결, 730건+ 해시 사전 필터링, `DELETED` 폐기 영향도, 4종 사양서(`SyRS·SRS·SyRTS·SRTS`) 명시, 무방향 집합 채점 기준 추가

---

## 1. 과제 개요 및 현재 확보 자산

### 1.1 과제 선정 배경 (15번 과제 핵심)
* 완성차 수주(RFQ) 또는 신규 고객요구사양서(CRS) 접수 시, 복수의 문서(BSW·CAN·경고등·진단·Failsafe 등)를 엔지니어가 수작업으로 검토하고 하위 사양서 **4종(`SyRS`, `SRS`, `SyRTS`, `SRTS`)**과 **양방향 추적성(`RTM`)**을 작성하는 데 막대한 리소스가 투입됨.
* 기존 양산 CRS와 중복되는 항목을 걸러내지 못해 반복 검토가 발생하며, 복수 CRS 문서 간 정합성 불일치(수치·조건·안전 로직 충돌)를 개발 초기에 발견하지 못하면 후반부에 치명적인 재작업 비용이 발생함.

### 1.2 현재 확보 완료된 프로젝트 자산 (`bms-crs-poc/`)
| 경로 / 파일명 | 역할 | 상태 / 비고 |
| :--- | :--- | :--- |
| `input/` (공식 원본 4권) | AUTOSAR CAN·진단 R23-11(PDF 2권), foxBMS 2 master(RST), RIT-EVT Rev 2(RST) | **확보 완료** (원본 보존) |
| `data/v1_baseline/` (기존 CRS 3권) | `AUTOSAR R21-11` (CAN·진단 PDF 2권) + `foxBMS 2 v1.5.0` (RST 1권) | **확보 완료** (공식 구버전) |
| `data/v2_new/` (신규 CRS 4권) | `AUTOSAR R23-11` (PDF 2권) + `foxBMS 2 master` (RST) + `RIT-EVT Rev 2` (신규 합류 RST) | **확보 완료** (공식 최신본) |
| `docs_analysis.md` | 공식 문서 4권 분석 및 15번 과제 5대 영역 매핑 보고서 | **작성 완료** |
| `REQUIREMENTS_OVERVIEW.md` | 15번 과제 원문 해석 및 4권 입력 문서의 BMS 제어기 역할 정리 | **작성 완료** |
| `BMS_SRS_v1.0.docx` (**Baseline v1.1**) | **우리 회사 기준 사양서 템플릿 & 기존 자산** (`DOC-BMS-SRS-001`, 31개 원자적 요구사항, 8열 통일, `v1_baseline` 상위 CRS ID 매핑, 정량 수치·검증 방법·Heading 스타일 완비) | **업그레이드 완료** |

---

## 2. PoC 목표, 모듈 경계 및 범위 (Scope)

### 2.1 핵심 검증 기능 및 모듈 간 판정 경계 (In-Scope)
모듈 간 책임이 겹치지 않도록 **판정 대상과 실행 순서를 명확히 고정**합니다.  
**파이프라인 실행 순서**: `파싱(PDF/RST/DOCX) → 모듈 A(v2 내부 모순) & 모듈 B(v1↔v2 변경분) → 모듈 C(4종 사양서·RTM 생성, A의 Critical 모순 보류 태깅 반영) → 검증기(ID 무결성·수치 보존)`

1. **모듈 A — 신규 CRS 내부 정합성 불일치 자동 검출 (Intra-v2 Consistency Check)**
   * **판정 범위**: 오직 **신규 접수된 `data/v2_new/` 문서 세트 내부(문서 내 및 문서 간 교차)**의 상호 모순만 판별합니다. (`v1_baseline` 대비 의도적 버전 업그레이드는 모순으로 보지 않음)
   * **출력**: 충돌 `{ID_A, ID_B}` 쌍, 모순 유형·심각도(`Critical`/`Major`/`Minor`), 근거 조항, **고객사 개정 요청서(Q&A Issue List)** 초안.
   * **하위 파이프라인 연계 (`M1 → M3`)**: `Critical` 모순으로 판정된 CRS ID 목록을 모듈 C에 전달하여 결함 사양이 그대로 확정 문서화되는 것을 차단합니다.
2. **모듈 B — 기존 CRS 대비 변경분(Diff) 자동 분석 (Inter-Version Delta Analysis)**
   * **판정 범위**: 오직 **기존 `data/v1_baseline/` ↔ 신규 `data/v2_new/` 버전 간** 차이만 대조합니다. (`v2_new`에 신규 합류한 `RIT-EVT` 문서는 `ADDED`로 분류)
   * **대용량(v1 276건 / v2 355건) 2단계 필터링**:
     1. **1단계(결정론적 사전 필터, LLM 호출 0회)**: `req_id` 매칭 + 정규화 텍스트 해시(Hash) 완전 일치 항목은 즉시 `UNCHANGED`로 분류하여 API 비용·지연을 90% 이상 절감.
     2. **2단계(Gemini API 정밀 분류)**: 텍스트가 변경되었거나 신규·삭제된 후보군만 LLM에 투입하여 `UNCHANGED(표현만 바뀐 동일 의미)` / `MODIFIED` / `ADDED` / `DELETED`로 정밀 분류.
   * **기존 SRS 영향도 분석**: `MODIFIED` 항목은 기존 `BMS_SRS_v1.0.docx`의 수정 영향 조항을, **`DELETED` 항목은 연결된 기존 SRS 조항의 `[폐기 검토 / Deprecated]` 영향**을 함께 표시합니다.
3. **모듈 C — 4종 하위 사양서(`SyRS·SRS·SyRTS·SRTS`) 및 양방향 추적성(`RTM`) 자동 생성**
   * **판정 범위**: 모듈 B에서 선별된 `ADDED` 및 `MODIFIED` CRS 항목을 대상으로 `BMS_SRS_v1.0.docx` v1.1 양식(8열 구조)을 준용해 **4종 사양서 초안**과 **전체 V-모델 양방향 추적성(`CRS ↔ SyRS ↔ SRS ↔ SyRTS·SRTS`)**을 자동 생성합니다.
   * **모순 항목 안전 처리**: 모듈 A에서 `Critical` 모순으로 전달된 CRS 항목은 초안 생성 시 **`[보류 / 고객 Q&A 확인 필요]`** 상태 태그를 자동 부착합니다.
   * **출력 파일**: Word 4개(`BMS_SyRS_v2.0.docx`, `BMS_SRS_v2.0.docx`, `BMS_SyRTS_v2.0.docx`, `BMS_SRTS_v2.0.docx`) + 통합 Excel 1개(`BMS_RTM_v2.0.xlsx`).

### 2.2 제외 범위 (Out-of-Scope)
개인 프로젝트 일정(조기 완료 목표) 내 핵심 기능 완성도와 정량 검증 신뢰도에 집중하기 위해 아래 항목은 본과제 확장 범위로 분리합니다.
* 사내 요구사항 관리 시스템(ALM, IBM DOORS, Polarion 등) 실시간 양방향 API 연동
* 200~300개 워드 문서의 분산 배치 처리 (PoC에서는 공식 문서 4권 + OEM 추가 CRS 1권 세트 총 `v1` 276건 / `v2` 355건 규모의 해시 필터 + 하이브리드 RAG 구조로 확장성 검증)
* 이미지/회로도(Visio, CAD) 내 복잡한 도면 OCR 및 자동 해석 (표·텍스트 중심 처리)

---

## 3. 시스템 아키텍처 개요

```mermaid
flowchart TD
    A["웹 대시보드 입력 (PDF / RST / DOCX)<br/>- 기존 양산 CRS (v1_baseline 3권)<br/>- 신규 수주 CRS (v2_new 4권 + OEM 추가 CRS)"] --> B["1. 통합 구조화 파서 (src/parser.py)<br/>pypdf + RST 파서 + python-docx → 통합 JSON 카드 + 수치 추출"]
    R["레퍼런스 지식베이스<br/>BMS_SRS_v1.0 (v1.2) + 공식 원문 355건"] --> V["2. 하이브리드 RAG 인덱스 (src/rag_store.py)<br/>NumPy 임베딩 벡터 + BM25 키워드 검색"]
    B --> F["고속 해시 사전 필터<br/>완전 일치 항목 즉시 UNCHANGED 스킵"]
    F --> M1["모듈 A: 정합성 불일치 검출기<br/>(v2_new 내부 교차 모순 + 고객 Q&A)"]
    F --> M2["모듈 B: 변경분(Diff) 분석기<br/>(v1↔v2 분류 + MODIFIED/DELETED SRS 영향도)"]
    V --> M1
    V --> M2
    M1 -->|"Critical 모순 ID<br/>[보류/Q&A 필요] 태깅 전달"| M3["모듈 C: 4종 사양서·추적성 생성기<br/>(SyRS·SRS·SyRTS·SRTS + 양방향 RTM)"]
    M2 -->|"ADDED / MODIFIED 항목"| M3
    V --> M3
    M1 --> G["ID 참조 무결성 & 수치 보존 검증기<br/>(실존 ID 0% 오류 + 핵심 수치 대조)"]
    M2 --> G
    M3 --> G
    G --> UI["Streamlit 웹 대시보드 (app.py / Community Cloud 무료 배포)<br/>3개 탭 조회 + Word 4종 & RTM Excel 다운로드"]
```

### 확정 기술 스택 (개인 프로젝트·조기 완료 최적화)
* **언어 / 백엔드**: Python 3.10+
* **문서 파싱 (3종 포맷 통합)**: `pypdf` (AUTOSAR PDF 파싱), Python 표준 Regex/텍스트 파서 (foxBMS 2·RIT-EVT `.rst` 파싱), `python-docx` (`BMS_SRS_v1.0.docx` 및 사용자 업로드 `.docx` 파싱·4종 워드 생성)
* **엑셀 / 데이터 처리**: `openpyxl`, `pandas` (`BMS_RTM_v2.0.xlsx` 및 Q&A 리포트 생성)
* **LLM & 구조화 출력**: **Gemini API (`google-genai`)** — JSON Schema 기반 Structured Output 활용, `.env` / Streamlit Secrets 키 관리
* **RAG / 검색**: `numpy` (Gemini 임베딩 코사인 유사도) + `rank-bm25` 하이브리드 검색 *(Streamlit Community Cloud 무료 배포 시 `chromadb` SQLite 빌드 오류를 원천 차단하는 경량 무오류 구조)*
* **프론트엔드 UI / 배포**: `Streamlit` (`app.py`) + **Streamlit Community Cloud** 무료 배포

---

## 4. 단계별 상세 진행 가이드라인 (Step 1 ~ Step 5)

### Step 1. 개발 환경 세팅 및 통합 파서(`src/parser.py`) 구현
**목표**: 3가지 포맷(PDF·RST·DOCX)의 실제 공식 문서들을 손실 없이 동일한 요구사항 카드(JSON)로 추출하고, 실제 `v1_baseline ↔ v2_new` 1차 변경 통계를 확인합니다.

* **세부 작업**:
  - [ ] `requirements.txt`, `.env.example`, `.gitignore` 생성 및 필수 패키지 설치 확인
  - [ ] `src/parser.py` 구현:
    * **AUTOSAR PDF 파서**: `[SRS_Can_*]`, `[RS_Diag_*]` 공식 ID 블록과 `Description` 추출
    * **RST 파서**: `foxBMS 2`, `RIT-EVT`의 섹션 제목·요구사항 문단 추출 및 정규 ID(`FOX-*`, `RIT-*`) 부여
    * **DOCX 파서**: `BMS_SRS_v1.0.docx` (v1.1) 및 향후 업로드 `.docx`의 `Heading 1/2` + 표 행 추출
    * **수치 자동 추출**: `V`, `A`, `ms`, `s`, `KB`, `℃`, `ASIL` 등 핵심 파라미터 리스트를 JSON 카드에 동시 저장
  - [ ] `v1_baseline`(3권), `v2_new`(4권), `BMS_SRS_v1.0.docx` 전수 파싱 테스트 및 `data/parsed/` 저장

* **산출물**: `requirements.txt`, `.env.example`, `src/parser.py`, `data/parsed/*.json`

---

### Step 2. 정량 평가용 정답지(`eval/ground_truth.json`) 및 충돌 테스트 세트 확정
**목표**: 공식 원문 4권은 한 글자도 훼손하지 않고 보존하면서, Recall과 Precision을 객관적으로 채점할 수 있는 정답지를 완성합니다.

* **정합성 불일치(모순) 표본 12~15건 + 비충돌 유사 쌍 10~12건 확보 전략**:
  1. **1차 — 공식 원문 4권 간 자연 충돌 발굴**: 파싱된 `v2_new` 4권(`AUTOSAR CAN`, `AUTOSAR Diag`, `foxBMS 2`, `RIT-EVT`) 사이에 실제로 존재하는 교차 충돌(예: `RIT-EVT 64KB Flash` vs `AUTOSAR Primary/User Fault Memory`, `CANopen` vs `AUTOSAR CAN/UDS`, `BMS OK` 제어 조건 차이 등)을 우선 수집합니다.
  2. **2차 — 원문 보존형 OEM 추가/오버라이드 CRS 문서 1권 보강**: 4권의 공식 원본 파일은 바이트 단위로 그대로 보존하되, 통계적으로 유의미한 표본(충돌 **12~15건**)을 채우기 위한 부족분만 별도 파일 **`data/v2_new/4_OEM_Override_CRS_v2.docx`** (*완성차 고객사 추가 요구사항서*)에 수록합니다. *(실제 완성차에서도 국제 표준 위에 OEM 추가 사양서가 얹히면서 충돌이 발생하는 실무 구조와 동일)*
  3. **비충돌 유사 쌍(Hard Negative) 10~12건 구축**: 비슷해 보이지만 실제로는 정상 계층·예외 관계인 쌍(예: 과전압 경고 `4.25V` vs 치명 차단 `4.30V`, `SRS-FS-001` 일반 개방 vs `SRS-FS-003` 500A 초과 퓨즈 대기 예외 등)을 정답지에 포함해 Precision(오탐률)을 엄밀히 측정합니다.
  4. **Zero-Leakage 원칙**: 모듈 A/B/C 프롬프트에 특정 충돌 예시나 정답 키워드를 하드코딩하지 않고 일반 BMS 엔지니어링 검토 규칙만 적용합니다.

* **세부 작업**:
  - [ ] Step 1 파싱 결과 기반으로 `v1_baseline ↔ v2_new` 실제 Diff 정답 목록 추출 (AUTOSAR 공식 변경 이력 및 foxBMS 태그 diff 대조)
  - [ ] `v2_new` 자연 충돌 발굴 + 필요 시 `data/v2_new/4_OEM_Override_CRS_v2.docx` 작성
  - [ ] `eval/ground_truth.json` 작성 (`diff_labels`, `conflicts`, `non_conflicts_hard_negative`, `expected_parameters`)

* **산출물**: `data/v2_new/4_OEM_Override_CRS_v2.docx` (필요 시), `eval/ground_truth.json`

---

### Step 3. Gemini API 3대 핵심 엔진, 검증기 및 산출물 내보내기 구현 (`src/`)
**목표**: 웹 대시보드 뒤에서 동작할 모든 백엔드 엔진 모듈을 구현합니다.

* **RAG 인덱스 (`src/rag_store.py`)**: `BMS_SRS_v1.0.docx` + 파싱된 공식 원문 730건+ 인덱싱
* **모듈 A (`src/consistency_checker.py`)**: `v2_new` 내부 키워드/파라미터 공유 후보 쌍 추출 → Gemini API 교차 검증 → 충돌 쌍·심각도·고객 Q&A 생성 + `Critical` 모순 ID를 모듈 C로 전달
* **모듈 B (`src/diff_analyzer.py`)**: 1단계 해시 완전 일치 스킵(`UNCHANGED`) → 2단계 Gemini API 정밀 Diff(`UNCHANGED`/`MODIFIED`/`ADDED`/`DELETED`) + `BMS_SRS_v1.0.docx` 대상 `MODIFIED` 수정 영향도 및 **`DELETED` 폐기(`[Deprecated]`) 영향도** 매핑
* **모듈 C (`src/spec_generator.py`)**: `ADDED`·`MODIFIED` CRS 항목별 `parent_crs_id` 강제 바인딩 → **4종 사양서(`SyRS`, `SRS`, `SyRTS`, `SRTS`)** 초안 및 전체 V-모델 **양방향 추적성(`RTM`)** 생성 (`Critical` 모순 항목은 `[보류 / 고객 Q&A 확인 필요]` 자동 태깅)
* **검증기 (`src/validator.py`)**:
  * **ID 참조 무결성**: 모든 `CRS ID` 실존 여부(Invalid ID 0%) + 미연결(`Unmapped`)/고아(`Orphan`) 자동 체크
  * **핵심 수치 보존율 (Parameter Fidelity)**: 입력 CRS의 핵심 수치·단위·등급이 생성된 4종 사양서에 누락·왜곡 없이 반영되었는지 자동 대조
* **내보내기 (`src/exporter.py`)**: `BMS_SRS_v1.0.docx` 스타일을 준용한 **Word 4개 파일(`SyRS`, `SRS`, `SyRTS`, `SRTS`)** + **통합 Excel(`BMS_RTM_v2.0.xlsx`, 고객 Q&A 시트 포함)** 생성

---

### Step 4. 정량 평가(KPI 검증) 및 프롬프트 튜닝 *(UI 연결 전 성능 확정)*
**목표**: `eval/ground_truth.json`을 기준으로 정량 KPI를 측정하고 목표치를 달성합니다.

* **충돌 쌍 채점 규칙 (`eval/run_eval.py`)**:
  * 충돌 쌍 `(ID_A, ID_B)`는 순서에 무관한 **무방향 집합 `{ID_A, ID_B}` 일치**를 정답(TP)으로 인정합니다.
  * 1개 요구사항이 복수 요구사항과 얽힌 `1:N` 복합 충돌의 경우, 정답지 내 개별 핵심 쌍 단위로 분해하여 정밀도·재현율을 산출합니다.

* **PoC 성공 기준 (정량 KPI)**:
  | 평가 항목 | 측정 지표 | 목표 기준 | 검증 방법 |
  | :--- | :--- | :---: | :--- |
  | **정합성 불일치 검출** | 재현율 (Recall) / 정밀도 (Precision) | Recall **≥ 85%**<br/>Precision **≥ 80%** | 충돌 12~15건 + 비충돌 유사 쌍 10~12건 무방향 집합 `{ID_A, ID_B}` 혼동 행렬 채점 |
  | **변경분(Diff) 분류** | 4클래스 분류 정확도 (동일/수정/신규/삭제) | **≥ 90%** | `v1_baseline ↔ v2_new` 실제 변경 이력 정답지 대조 |
  | **ID 참조 무결성** | 존재하지 않는 ID 참조율 (Invalid ID Rate) | **0%** | `validator.py` 프로그램적 전수 검증 |
  | **핵심 수치 보존율** | Parameter Fidelity (수치·조건 정확 반영률) | **≥ 95%** | CRS 핵심 수치 ↔ 생성 4종 사양서 자동·샘플 대조 |
  | **추적성(RTM) 커버리지** | 변경·신규 CRS → SyRS → SRS → SyRTS/SRTS 연결률 | **100%** *(기본 조건)* | 미연결 요구사항 누락 여부 자동 체크 |
  | **업무 효율성 (시뮬레이션)** | 검토·초안 작성 소요 시간 단축률 | **≥ 70% 단축** | 수작업 기준 시간 vs AI 초안+검수 시간 비교 |

* **산출물**: `eval/run_eval.py`, `eval/eval_report.md`

---

### Step 5. Streamlit 웹 대시보드(`app.py`) 구현·무료 배포 및 최종 보고서 마무리
**목표**: 검증 완료된 엔진을 직관적인 웹 대시보드로 연결해 시연·배포하고 최종 산출물(`POC.docx`)을 완성합니다.

* **웹 대시보드 (`app.py`) 구성**:
  - [ ] **사이드바**: 기존 CRS(`v1`)·신규 CRS(`v2`) 파일 업로드 + **원클릭 샘플 로드** + Gemini API 실행 버튼
  - [ ] **상단 KPI 요약 카드**: 총 요구사항 수 / 중복 제거율(%) / 모순 건수 / ID 참조 무결성
  - [ ] **탭 1 (정합성 모순)**: 심각도 필터, 좌우 나란히(Side-by-Side) 비교, 고객사 Q&A 엑셀 다운로드
  - [ ] **탭 2 (변경분 Diff)**: `중복 숨기기` 토글, `v1↔v2` 차이 하이라이트, 기존 `BMS_SRS_v1.0` 수정/폐기 영향도 표시
  - [ ] **탭 3 (4종 사양서 & RTM)**: `SyRS·SRS·SyRTS·SRTS·RTM` 미리보기 (`[보류/Q&A 확인 필요]` 배지 포함) + **Word 4개 & Excel 1개 원클릭 다운로드**
  - [ ] **배포**: **Streamlit Community Cloud** 무료 배포 (`Secrets`에 `GEMINI_API_KEY` 등록) 및 `POC.docx` 최종 수치·캡처 반영

---

## 5. 조기 완료 목표 일정표 (마감 12/20, 목표 완료 12/12)

| 일정 | 단계 | 핵심 목표 및 완료 산출물 |
| :--- | :--- | :--- |
| **Day 1~2** (12/01~12/02) | **Step 1 & 2** | 환경 세팅, `src/parser.py` (PDF/RST/DOCX) 완료, `v1↔v2` 실제 Diff 확인, `eval/ground_truth.json` 확정 |
| **Day 3~5** (12/03~12/05) | **Step 3** | `rag_store.py`, 모듈 A(정합성)·B(Diff+해시 필터)·C(4종 사양서/RTM, `M1→M3` 보류 태깅), `validator.py`, `exporter.py` 구현 |
| **Day 6~7** (12/06~12/07) | **Step 4** | `eval/run_eval.py` 정량 KPI 측정, 오탐/미탐 분석 및 프롬프트 튜닝, `eval_report.md` 작성 |
| **Day 8~10** (12/08~12/10) | **Step 5 (UI/배포)** | `app.py` (Streamlit 웹 대시보드) 구현 및 **Streamlit Community Cloud** 무료 배포 테스트 |
| **Day 11~12** (12/11~12/12) | **Step 5 (마감)** | `POC.docx` 및 발표자료에 실측 KPI·시연 화면 반영, 최종 리허설 *(12/20 마감까지 8일 여유 확보)* |

---

## 6. 프로젝트 디렉토리 구조

```text
bms-crs-poc/
├── input/                                 # 수집된 공식 원본 문서 4권 (원본 보존 완료)
├── docs_analysis.md                       # 공식 문서 4권 분석 및 5대 영역 매핑 (완료)
├── REQUIREMENTS_OVERVIEW.md               # 15번 과제 원문 해석 및 4권 역할 정리 (완료)
├── BMS_SRS_v1.0.docx                      # 우리 회사 기준 사양서 템플릿 Baseline v1.1 (완료)
├── PROJECT_GUIDELINE.md                   # 본 진행 가이드라인 문서 (v3.0)
├── data/
│   ├── v1_baseline/                       # 기존 양산 CRS (공식 과거 버전 3권 — 완료)
│   │   ├── 1_AUTOSAR_SRS_CAN_v1.pdf
│   │   ├── 1_AUTOSAR_RS_Diagnostics_v1.pdf
│   │   └── 2_foxBMS2_Core_Specs_v1.rst
│   ├── v2_new/                            # 신규 수주 CRS (공식 최신 버전 4권 — 완료)
│   │   ├── 1_AUTOSAR_SRS_CAN_v2.pdf
│   │   ├── 1_AUTOSAR_RS_Diagnostics_v2.pdf
│   │   ├── 2_foxBMS2_Core_Specs_v2.rst
│   │   ├── 3_RIT_EVT_BMS_SRS_v2.rst
│   │   └── 4_OEM_Override_CRS_v2.docx     # [Step 2] 원문 보존형 OEM 추가/충돌 테스트 CRS (필요 시)
│   └── parsed/                            # [Step 1] 통합 파싱 결과 JSON 카드
├── eval/
│   ├── ground_truth.json                  # [Step 2] 정량 평가 정답지 (Diff + 충돌/비충돌 + 수치)
│   ├── run_eval.py                        # [Step 4] 무방향 집합 기반 자동 KPI 채점 스크립트
│   └── eval_report.md                     # [Step 4] 실측 KPI 평가 리포트
├── src/
│   ├── parser.py                          # [Step 1] PDF(pypdf) + RST + DOCX 통합 파서
│   ├── rag_store.py                       # [Step 3] RAG 벡터 DB 검색 엔진 (730건+ 인덱싱)
│   ├── consistency_checker.py             # [Step 3] 모듈 A: v2_new 내부 정합성 불일치 검출기
│   ├── diff_analyzer.py                   # [Step 3] 모듈 B: 해시 필터 + v1↔v2 Diff & SRS 영향도 분석기
│   ├── spec_generator.py                  # [Step 3] 모듈 C: SyRS·SRS·SyRTS·SRTS 및 양방향 RTM 생성기
│   ├── validator.py                       # [Step 3] ID 참조 무결성 & 핵심 수치 보존 검증기
│   └── exporter.py                        # [Step 3] Word 4종(.docx) & 통합 RTM Excel(.xlsx) 내보내기
├── output/                                # 자동 생성된 4종 초안 Word, RTM/Q&A Excel
├── app.py                                 # [Step 5] Streamlit 웹 대시보드 (Community Cloud 배포용)
├── requirements.txt                       # [Step 1] Python 의존성 목록
└── .env.example                           # [Step 1] GEMINI_API_KEY 환경 변수 템플릿
```
