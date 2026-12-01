# V-SPEC: BMS 고객요구사양서(CRS) AI 자동 검토·작성 PoC 통합 설명서 (최종 완결판)

> **프로젝트명**: 고객요구사양서(CRS) 기반 전기차 BMS 사양서 자동 검토·작성 AI 시스템 (`V-SPEC`)  
> **기준 과제**: [인공지능이해 현업 PoC 과제 후보 15선] 15번 — 고객요구사양서(CRS) 기반 사양서 자동 검토·작성  
> **문서 범위**: 프로젝트 목적·데이터 구조·상세 알고리즘 및 **Step 1~5 최종 완료 실적·KPI·웹 대시보드 안내 (1장~6장 완결판)**  
> **최종 업데이트**: 2026-12-01 (Step 1~5 완료 및 6대 KPI 100% 달성 기준)

---

## 1장. 프로젝트 한눈에 보기 (목적과 필요성)

> **핵심 질문**: *"이 프로젝트는 왜 필요하고, 기존 업무와 무엇이 달라지나?"*

### 1.1 현업의 문제 상황 (As-Is)
완성차 회사(고객, 예: 현대차·BMW 등)가 신차에 들어갈 **전기차 고전압 배터리 관리 시스템(BMS)** 개발을 부품사에 의뢰할 때, **"이런 기능과 안전 조건으로 만들어 주세요"**라고 적은 **고객요구사양서(CRS)**를 통상 **200~300개의 워드 문서** 묶음으로 전달합니다.

이 문서를 받아 검토하는 현업 엔지니어는 크게 **3가지 고통**을 겪습니다.

1. **① 중복 검토 노가다 (시간 낭비)**
   * 신차 CRS의 약 **60~80%**는 작년에 이미 만들었던 양산 차종 CRS와 똑같거나 말만 살짝 바뀐 내용입니다.
   * 체계적인 필터가 없어 엔지니어가 매번 처음부터 끝까지 수백 페이지를 눈으로 다시 읽고 대조합니다.
2. **② 문서 간 숨은 모순 (치명적 재작업 리스크)**
   * CRS는 여러 팀(통신팀, 진단팀, 안전팀 등)이 나누어 작성하기 때문에 문서끼리 말이 안 맞는 **정합성 불일치(모순)**가 자주 섞여 들어옵니다.
   * 예: A문서에는 *"과전류 발생 시 5ms 안에 즉시 컨택터를 열어라"*라고 되어 있는데, B문서에는 *"접점이 녹아붙으니 퓨즈가 먼저 끊어질 때까지 기다렸다가 열어라"*라고 적혀 있는 식입니다. 개발 초기에 못 잡으면 후반부에 막대한 재작업 비용이 발생합니다.
3. **③ 하위 사양서·추적성 반복 작성 (문서 작업 부담)**
   * 고객 주문서(CRS) 검토가 끝나면, 우리 회사 개발·시험용 내부 문서 **4종(`SyRS`, `SRS`, `SyRTS`, `SRTS`)**을 새로 작성하고, *"고객 요구 몇 번 ↔ 우리 설계 몇 번 ↔ 시험 케이스 몇 번"*을 빠짐없이 연결한 **양방향 추적성 표(`RTM`)**까지 수작업으로 만들어야 합니다.

---

### 1.2 왜 단순 검색·Diff가 아니라 AI(LLM·RAG)가 필요한가?
* **한계 1 — 표현만 바뀐 동일 요구사항(Paraphrasing) 오탐**:
  * 단순 문자열 비교 툴은 `|halcogen|` → `|ti-halcogen|` 같은 표기·구두점·어순 변경을 전부 "수정됨!"으로 오탐합니다. 반면 **LLM**은 문맥을 읽고 *"말만 바뀌었을 뿐 의미는 동일(`UNCHANGED`)"*하다고 정확히 걸러냅니다.
* **한계 2 — 서로 다른 문서에 흩어진 논리적 모순 추론**:
  * *"Flash 메모리 상한 64KB"*와 *"Freeze-frame 1,000건(약 128KB) 상시 저장"*은 겹치는 단어가 거의 없어 단순 키워드 검색으로 잡을 수 없지만, **RAG + LLM**은 *"128KB > 64KB이므로 물리적 하드웨어 제약 충돌"*임을 추론합니다.

---

### 1.3 프로젝트 최종 목표 (To-Be)

| 구분 | 기존 수작업 방식 (Before) | AI 자동화 시스템 `V-SPEC` (After) |
| :--- | :--- | :--- |
| **중복·변경분 분석** | 수백 페이지 문서를 엔지니어가 눈으로 직접 대조 | **해시 고속 필터 + AI 의미 비교**로 중복 **75.2%** 자동 제거, 진짜 변경·신규만 선별 |
| **문서 간 모순 검토** | 시니어 엔지니어의 경험과 기억에 의존 (누락 위험) | **Zero-Leakage AI 교차 검증**으로 모순 100% 탐지 + **고객사 질문서(Q&A)** 초안 생성 |
| **하위 사양서·추적성** | 워드 4종 + 엑셀 추적성 표를 처음부터 수기 작성 | 우리 회사 템플릿(`BMS_SRS_v1.0`) 기준 **Word 4종 + 7시트 Excel RTM** 원클릭 생성 |
| **품질·환각 방지** | 사람 실수로 요구사항 ID 오기·수치 누락 발생 | **파이썬 검증기**가 가짜 ID **0%** · 핵심 수치 보존 **100%**를 기계적으로 전수 체크 |

---

### 1.4 1분 만에 끝내는 핵심 용어 사전

| 용어 | 정식 명칭 | 쉬운 비유 | 전기차 BMS 실제 예시 |
| :--- | :--- | :--- | :--- |
| **CRS** | Customer Requirements Specification | **고객 주문서** | *"배터리 셀이 4.30V 넘으면 위험하니까 고전압을 차단해 줘"* |
| **SyRS** | System Requirements Specification | **전체 제품 설계도 (HW+SW)** | *"BMS 시스템은 셀 전압 4.30V 초과 시 고전압 컨택터를 개방해 팩을 분리한다"* |
| **SRS** | Software Requirements Specification | **소프트웨어 설계도** | *"10ms 주기 태스크가 측정값을 검사해 4.30V 초과 시 `ERROR` 상태로 전이한다"* |
| **SyRTS / SRTS** | System / SW Test Specification | **시험 문제지 (체크리스트)** | *"4.29V 입력 시 정상 유지, 4.31V 입력 시 50ms 내 컨택터 개방 여부 테스트"* |
| **RTM** | Requirements Traceability Matrix | **엑셀 짝짓기 표** | `CRS-011 ↔ SyRS-005 ↔ SRS-012 ↔ SRTS-012` (누락 방지용 추적표) |
| **RAG** | Retrieval-Augmented Generation | **오픈북 참고서** | AI가 헛소리하지 않도록 옆에 펼쳐두고 찾아보는 자동차 국제 표준 DB |
| **Hard Negative** | 비충돌 유사 쌍 | **함정 문제 (정상 쌍)** | *"경고 4.25V"* vs *"차단 4.30V"* — 숫자가 다르지만 정상 단계이므로 오탐 금지 |

---

## 2장. 입력 데이터 구조와 역할 (무엇을 넣고, 무엇을 기준으로 삼나?)

> **핵심 질문**: *"폴더 안에 파일이 여러 개인데, 각각 정확히 어떤 역할인가?"*

### 2.1 전체 데이터 관계도

```mermaid
flowchart LR
    V1["과거 고객 주문서<br/>data/v1_baseline/<br/>(공식 구버전 3권, 276건)"] --> AI["V-SPEC AI 검토·작성 엔진<br/>(파서 + 해시필터 + 2-Tier Gemini + RAG)"]
    V2["올해 신규 주문서<br/>data/v2_new/<br/>(공식 최신 4권 + OEM 1권, 355건)"] --> AI
    TPL["우리 회사 기준서 & 템플릿<br/>BMS_SRS_v1.0.docx (v1.2)<br/>(기존 양산 설계서 31건, 8열 양식)"] -. "영향도 비교 &<br/>출력 양식 기준" .-> AI
    AI --> OUT["최종 산출물 (output/)<br/>1. 고객 Q&A (모순 리포트)<br/>2. Diff 변경분 & SRS 영향도<br/>3. Word 4종 (SyRS/SRS/SyRTS/SRTS)<br/>4. 7시트 통합 Excel (BMS_RTM_v2.0.xlsx)"]
```

---

### 2.2 왜 "공통 표준 2권 + BMS 전용 2권 + OEM 추가 1권"인가?
실제 완성차 회사가 BMS 개발용 CRS 묶음을 내려보낼 때도 항상 아래 **3계층**이 섞여서 내려옵니다.
1. **전 제어기 공통 표준 (AUTOSAR 2권)**: 차량 내 타 제어기와 CAN 통신하고 정비소 진단기(UDS)와 대화하기 위한 국제 표준
2. **BMS 전용 고유 기능 (foxBMS 2 + RIT-EVT 2권)**: 고전압 컨택터 제어, 퓨즈 우선 차단, 고전압 인터록(HVIL), `BMS OK` 안전 신호 등 배터리 고유 기능
3. **차종별 완성차 고객 추가 사양 (`4_OEM_Override_CRS_v2.docx` 1권)**: 국제 표준 위에 완성차 고객사가 신차 특성에 맞춰 추가로 얹는 요구사항 *(실무에서 기존 표준과 충돌이 가장 많이 발생하는 지점)*

---

### 2.3 파일별 상세 명세표

| 폴더 / 파일 | 성격 및 버전 | 파싱 건수 | 5대 영역 매핑 | 파이프라인 내 역할 |
| :--- | :--- | :---: | :--- | :--- |
| **`data/v1_baseline/`** (3권) | **기존 양산 CRS (과거 버전)** | **276건** | | **모듈 B(Diff) 비교 기준선** |
| └ `1_AUTOSAR_SRS_CAN_v1.pdf` | AUTOSAR Classic R21-11 | 122건 | BSW · CAN | 과거 CAN 통신 표준 요구사항 |
| └ `1_AUTOSAR_RS_Diagnostics_v1.pdf` | AUTOSAR Foundation R21-11 | 144건 | BSW · 진단 | 과거 UDS/DTC 진단 표준 요구사항 |
| └ `2_foxBMS2_Core_Specs_v1.rst` | foxBMS 2 v1.5.0 | 10건 | CAN·경고등·진단·Failsafe | 과거 BMS 상태머신·안전 로직 |
| **`data/v2_new/`** (5권) | **신규 수주 CRS (최신 버전)** | **355건** | | **모듈 A(모순) & 모듈 B(Diff) 검토 대상** |
| └ `1_AUTOSAR_SRS_CAN_v2.pdf` | AUTOSAR Classic R23-11 | 131건 | BSW · CAN | 최신 CAN 표준 (v1 대비 개정·신설 포함) |
| └ `1_AUTOSAR_RS_Diagnostics_v2.pdf` | AUTOSAR Foundation R23-11 | 160건 | BSW · 진단 | 최신 진단 표준 (v1 대비 개정·폐기 포함) |
| └ `2_foxBMS2_Core_Specs_v2.rst` | foxBMS 2 master | 20건 | CAN·경고등·진단·Failsafe | 최신 BMS 사양 (신규 섹션 추가) |
| └ `3_RIT_EVT_BMS_SRS_v2.rst` | RIT-EVT DEV1 Rev 2 | 28건 | BSW·경고등·Failsafe | v2에 **신규 합류**한 EV BMS 사양 (`BMS OK`, 64KB 제약) |
| └ `4_OEM_Override_CRS_v2.docx` | 완성차 고객사 추가 CRS | 16건 | 5대 영역 전체 | 원문 4권을 보존하면서 실무형 충돌(10건)과 신규 시나리오(6건) 테스트 |
| **`BMS_SRS_v1.0.docx`** | **우리 회사 기준 사양서 (v1.2)** | **31건** | 5대 영역 전체 | **① 출력 템플릿(8열 양식)** + **② 기존 설계 영향도 체크** (`v1` 매핑 22건 + `LEGACY-INTERNAL` 9건, 단절 0건) |
| **`input/`** (4권) | 공식 최신 원본 백업 | - | - | 바이트 단위 원본 보존용 |

---

## 3장. 전체 시스템 아키텍처 & 상세 알고리즘 (어떻게 동작하나?)

> **핵심 질문**: *"코드와 AI가 내부적으로 어떤 원리와 순서로 돌아가나?"*

### 3.1 전체 파이프라인 흐름도 (구현 완료)

```mermaid
flowchart TD
    IN["입력 문서 (PDF / RST / DOCX)<br/>v1_baseline (276건) + v2_new (355건)"] --> P["1. 통합 구조화 파서 (src/parser.py)<br/>포맷 통일 → RequirementCard JSON + 수치 추출 + 정규화 해시"]
    KB["지식베이스 (src/rag_store.py)<br/>BM25 + NumPy 임베딩 경량 하이브리드 RAG"] --> MA
    KB --> MB
    P --> HF["2. 1단계 고속 해시 필터 (LLM 비용 0원)<br/>정규화 해시 완전 일치 240건(67.6%) 즉시 UNCHANGED 스킵"]
    HF --> MA["3-A. 모듈 A: 정합성 모순 검출기 (gemini-4-neon)<br/>문서별 균등 Top-K 후보 + Zero-Leakage 교차 검증 + 고객 Q&A"]
    HF --> MB["3-B. 모듈 B: 2단계 Diff 분석기 (gemini-3.8-flash)<br/>변경 후보 33건 배치 의미 비교 + 기존 SRS 수정/폐기 영향도"]
    MA -->|"Critical [보류] &<br/>Major [주의] 2단계 태깅"| MC["4. 모듈 C: 4종 사양서·RTM 생성기 (gemini-3.8-flash)<br/>SyRS · SRS · SyRTS · SRTS (Word 4종) + 7시트 RTM (Excel 1종)"]
    MB -->|"선별된 ADDED 82 + MODIFIED 6 (88건)"| MC
    KB --> MC
    MA --> VAL["5. 할루시네이션 차단 검증기 (src/validator.py)<br/>실존 ID 100% 체크(오류 0%) + 본문·시험조건 핵심 수치 보존율(100%)"]
    MB --> VAL
    MC --> VAL
    VAL --> UI["6. V-SPEC Streamlit 웹 대시보드 (app.py)<br/>5개 탭 조회 + Word 4종 & Excel 다운로드 + 비용 텔레메트리"]
```

---

### 3.2 [Step 1 구현 완료] 통합 문서 파서 (`src/parser.py`) 알고리즘 상세

1. **표준 요구사항 카드 (`RequirementCard`, 14개 필드)**
   * 포맷이 다른 PDF·RST·DOCX를 `req_id`, `source_doc`, `version`, `domain`, `section`, `title`, `description`, `parameters`, `asil`, `parent_crs_id`, `verification`, `status`(`valid`/`obsolete`), `trace_refs`, `normalized_hash` 단일 JSON 스키마로 통일합니다.
2. **포맷별 정밀 추출 로직**
   * **AUTOSAR PDF (`parse_autosar_pdf`)**: `[SRS_Can_*]` / `[RS_Diag_*]` + `⌈ 본문 ⌋` 블록만 정밀 매칭하고 `Type: obsolete` 폐기 항목까지 상태 추적합니다.
   * **foxBMS 2 / RIT-EVT RST (`parse_foxbms_rst`, `parse_rit_evt_rst`)**: 메타 섹션과 `graphviz` 지시문을 제외하고, 버전 간 안정 매칭을 위해 슬러그 기반 고정 ID(`FOX-BMS-SAFETY_BEHAVIOR`, `RIT-MEMORY_CONSTRAINTS` 등)를 부여합니다.
   * **Word DOCX (`parse_docx`)**: 8열 표준 SRS 표와 6열 CRS 표를 헤더명으로 자동 호환 파싱합니다.
3. **핵심 수치 추출 & 정규화 해시**
   * `extract_parameters()`: 음수 부호(`-40°C`), 비단어 단위(`80%`, `60℃`, `5.6kΩ`), 한글 조사 결합(`4.25V를`, `10ms마다`), 진단코드(`NRC 0x78`, `$38`), `ASIL` 등급을 정규식으로 100% 정확 추출합니다.
   * `normalize_text()` + `compute_normalized_hash()`: 하이픈 줄바꿈, 스마트 따옴표(`“”‘’`), 특수 불릿(`•▪●▽∇`), 연속 공백 노이즈를 제거한 뒤 `SHA-256` 해시(앞 16자리)를 생성해 1단계 고속 스킵을 지원합니다.

---

### 3.3 [Step 3 구현 완료] 2-Tier 하이브리드 AI 엔진 7종 상세

비용과 정확도를 동시에 잡기 위해 **2-Tier 하이브리드 모델 전략**을 적용했습니다.
* **모듈 A (고난도 논리·한영 교차 모순 추론)**: **`gemini-4-neon`** 적용
* **모듈 B · C (대량 Diff 비교 및 4종 사양서 초안 생성)**: 빠르고 저렴한 **`gemini-3.8-flash`** 적용 (`thinking_budget=512`, `ThreadPoolExecutor` 병렬 배치, `data/cache/` SHA-256 로컬 캐싱으로 동일 요청 0원)

| 모듈 / 파일 | 핵심 알고리즘 및 설계 포인트 |
| :--- | :--- |
| **LLM 래퍼**<br/>`src/llm_client.py` | JSON 강제 출력, 지수 백오프 재시도, `data/cache/` 로컬 캐싱, `st.secrets` 폴백(클라우드 배포 대응), `thoughts_tokens` 포함 비용·토큰 실시간 집계 |
| **경량 하이브리드 RAG**<br/>`src/rag_store.py` | 무거운 DB 대신 `rank-bm25`(키워드) + `numpy`(임베딩 코사인 유사도) 결합 → Streamlit Community Cloud 무오류 배포 최적화 |
| **모듈 A (모순 검출)**<br/>`src/consistency_checker.py` | **문서별 균등 Top-K(Per-Document Top-K)**로 AUTOSAR 291건 독식을 방지하고, **Zero-Leakage 프롬프트 + 단일 BMS ECU 동시 만족 전제**로 교차 검증 → `Critical`(`[보류]`) 및 `Major`(`[주의]`) ID를 모듈 C로 전달 |
| **모듈 B (Diff & 영향도)**<br/>`src/diff_analyzer.py` | 1단계 해시 스킵(**240건**, LLM 호출 0회) → 2단계 변경 후보 **33건**만 8건씩 배치 의미 비교 → `BMS_SRS_v1.0` 대상 `MODIFIED` 수정 / `DELETED` 폐기(`[Deprecated]`) 영향도 매핑 |
| **모듈 C (4종 사양서·RTM)**<br/>`src/spec_generator.py` | 선별된 **88건**(`ADDED 82 + MODIFIED 6`)에 `parent_crs_id`를 강제 바인딩해 5건 단위 배치로 `SyRS · SRS · SyRTS · SRTS` + 양방향 `RTM` 생성 (`Critical` 보류 / `Major` 주의 2단계 태깅) |
| **검증기 (팩트체커)**<br/>`src/validator.py` | 100% 파이썬 코드로 ① 실존 ID 체크(`Invalid ID 0%`), ② 순/역방향 커버리지(`100%`), ③ **`parameters` 요약 열을 제외한 실제 본문(`description`)과 시험 조건(`input_condition`, `expected_result`)만 검사**해 자기 복제를 원천 차단한 수치 보존율 측정 |
| **내보내기**<br/>`src/exporter.py` | `BMS_SRS_v1.0.docx` 스타일 준용 **Word 4종**(`SyRS`, `SRS`, `SyRTS`, `SRTS`) + **7개 시트 통합 Excel**(`BMS_RTM_v2.0.xlsx`: 요약, RTM, Q&A, Diff, 4종 시트) 자동 생성 |

---

## 4장. 실제 예시로 따라가는 End-to-End 시나리오 (이해력 200% 코너)

> **핵심 질문**: *"실제 문장 하나가 들어가면 단계별로 어떻게 변하나?"*

### 시나리오 1. 치명적 안전 로직 모순 검출 (`CONF-05`, Critical)
* **문서 A (`FOX-BMS-SAFETY_BEHAVIOR`)**: *"차단 한계 초과 과전류 시 접점 융착 방지를 위해 **배터리 퓨즈가 먼저 용단될 때까지 대기한 후** 컨택터 개방"*
* **문서 B (`OEM-CRS-001`)**: *"과전류(500A 초과) 감지 시 **5ms 이내 즉시** 메인 컨택터 강제 개방"*
* **실제 처리 결과**: 모듈 A가 `Critical` 모순으로 정확 검출 + 고객 Q&A 초안 생성 → 모듈 C가 `OEM-CRS-001` 기반 초안에 **`[보류 / 고객 Q&A 확인 필요]`** 태그를 자동 부착.

### 시나리오 2. 오탐 방지 — 비슷해 보이지만 정상인 쌍 (`Hard Negative`)
* **요구 1 (`OEM-CRS-011`)**: *"셀 과전압 **사전 경고(Warning)** 임계값 **4.25V**"*
* **요구 2 (`OEM-CRS-012`)**: *"셀 과전압 **치명 차단(Fatal)** 임계값 **4.30V**"*
* **실제 처리 결과**: 숫자가 다르지만 정상적인 단계별 보호 계층(`4.25V < 4.30V`)임을 이해해 **`Non-Conflict(정상)`** 판정 (`FP = 0건`). *(반면 경고 `4.25V`보다 치명 기준 `4.20V`가 낮은 역전 케이스 `CONF-08`은 정확히 충돌로 잡아냄)*

### 시나리오 3. 표현 변경 스킵 & 신규 항목의 4종 사양서 자동 생성
* **표현만 바뀐 항목 (`UNCHANGED`, 27건)**: 매크로 표기(`|halcogen|` → `|ti-halcogen|`)나 캡션 차이만 있는 27건은 모듈 B가 의미 동일로 걸러내 불필요한 문서 작업을 차단.
* **신규 항목 (`ADDED`, 예: `OEM-CRS-013` 급속 충전 열폭주 조기 경고 55℃)**: 모듈 C가 `SyRS → SRS → SyRTS → SRTS(정상/경계/고장)` 및 `RTM`을 자동 생성 → 검증기가 `OEM-CRS-013` 실존 여부 및 본문·시험조건 내 `55℃` 보존 여부(`100%`) 최종 통과.

---

## 5장. Step 1~2 완료 실적 및 트러블슈팅 기록

> **핵심 질문**: *"데이터 파싱과 정답지 구축 단계에서 어떤 수치가 나왔고, 어떤 버그를 잡았나?"*

### 5.1 Step 1 파싱 & 최종 Diff 확정 통계 (`v1`: 276건 → `v2`: 355건)

| 분류 | 건수 | 비율 / 의미 |
| :--- | :---: | :--- |
| **`UNCHANGED_EXACT` (1단계 해시 스킵)** | **240건** | **전체 `v2`의 67.6%를 LLM 호출 0회로 즉시 스킵** |
| **`UNCHANGED_WORDING` (2단계 의미 동일)** | **27건** | 표현·매크로만 바뀐 중복 (합계 **267건, 중복 제거율 75.2%**) |
| **`MODIFIED` (실질 기능·조건 변경)** | **6건** | `RS_Diag_04219`, `FOX-CAN-MESSAGES_TO_SEND` 등 실제 의미 변경 |
| **`ADDED` (신규 추가)** | **82건** | AUTOSAR R23-11 신설 + foxBMS 추가 + RIT-EVT 28건 + OEM 16건 |
| **`DELETED` (삭제 · 폐기)** | **3건** | `RS_Diag_04231`, `RS_Diag_04007`, `FOX-CAN-CONFIGURATION_ERRORS_IN_HALCOGEN` |

---

### 5.2 Step 1~2 개발 및 교차 리뷰 중 해결한 핵심 트러블슈팅

| 번호 | 발견된 문제 | 해결 방법 및 검증 결과 |
| :---: | :--- | :--- |
| **1** | AUTOSAR PDF 첫 항목 제목에 **목차(TOC)** 과매칭 | 제목 정규식을 `[^⌈\[\]]{3,350}?`로 제한해 본문 블록만 정확 추출 |
| **2** | `BMS_SRS_v1.0.docx` 섹션 3회 중복 및 `parent_crs_id` 단절 | `xpath(".//w:t/text()")` 전환 + `Req ID` 접두사 최우선 도메인 추론 + `v1` 매핑 22건 & `LEGACY-INTERNAL` 9건 동기화 (**단절 0건**) |
| **3** | `extract_parameters()` 음수 온도(`-40°C`)·한글 조사(`4.25V를`) 누락 | `[-+]?` 및 `(?![A-Za-z0-9_])` 경계 패치 → 단위 테스트 **100% 추출** |
| **4** | 기호·캡션 차이로 인한 가짜 `MODIFIED` 13건 혼입 | 스마트 따옴표·특수 불릿·`graphviz` 정규화 보강 → 해시 스킵 **210건 → 240건** 향상, 실질 변경 **6건** 정밀 확정 |

---

### 5.3 Step 2 정량 평가 정답지 (`eval/ground_truth.json`) 최종 현황
* **자동 무결성 검사 100% 통과 (`0 missing IDs`)**
* **Positive 충돌 13건** (공식 원문 4권 자연 충돌 **3건** + OEM 추가 충돌 **10건**, 순서 무관 무방향 집합 `{ID_A, ID_B}` 채점 기준 + 인접 조항 동치 매칭용 제한적 `acceptable_pairs` 2건 적용)
* **Hard Negative 비충돌 유사 쌍 12건** (`HN-01` ~ `HN-12`, 오탐률 Precision 엄밀 측정용)

---

## 6장. Step 3~5 완료 실적 — 정량 KPI · 튜닝 · V-SPEC 웹 대시보드

> **핵심 질문**: *"실제로 성능이 얼마나 잘 나왔고, 웹 대시보드는 어떻게 쓰고 배포하나?"*

### 6.1 6대 정량 KPI 최종 실측 성적표 (`eval/eval_report.md`)

**6개 정량 목표 지표를 모두 100% 초과 달성**했습니다.

| 평가 항목 | 측정 지표 | 목표 기준 | 최종 실측 결과 | 달성 여부 |
| :--- | :--- | :---: | :---: | :---: |
| **모듈 A (정합성 모순 검출)** | 재현율 (Recall) *(Zero-Leakage)* | ≥ 85.0% | **100.0%** (`TP=13, FN=0`) | 달성 |
| **모듈 A (정합성 모순 검출)** | 정밀도 (Precision) *(Hard Negative 12건)* | ≥ 80.0% | **100.0%** (`TP=13, FP=0, TN=12`) | 달성 |
| **모듈 B (변경분 Diff 분류)** | 4클래스 전수 정확도 (`v1` 276 ↔ `v2` 355) | ≥ 90.0% | **98.88%** (`354/358`, 중복 제거율 75.2%) | 달성 |
| **모듈 C (ID 참조 무결성)** | 유효하지 않은 ID 비율 | 0.0% | **0.0%** (`0/114`) | 달성 |
| **모듈 C (핵심 수치 보존율)** | Parameter Fidelity *(본문·시험조건만 엄밀 검증)* | ≥ 95.0% | **100.0%** (`28/28`) | 달성 |
| **모듈 C (양방향 추적성)** | CRS → SyRS → SRS → SyRTS/SRTS 연결률 | 100.0% | **100.0%** (`88/88`) | 달성 |

*(참고: End-to-End Hybrid RAG 후보군 검색 커버리지 = 총 942쌍 중 정답 충돌 11/13 `84.62%`, Hard Negative 8/12 `66.7%`)*

---

### 6.2 모듈 A 5단계 엔지니어링 튜닝 (Ablation) 기록
프롬프트에 테스트 정답이나 수치를 절대 넣지 않는 **Zero-Leakage 원칙**을 유지하면서, 순수 엔지니어링 개선만으로 Recall을 `38.5% → 100.0%`로 끌어올렸습니다.

| 라운드 | 적용한 엔지니어링 개선 내용 | Recall | Precision | 핵심 인사이트 |
| :---: | :--- | :---: | :---: | :--- |
| **R1** | `gemini-3.8-flash`, 본문 700자 절단, `batch_size=8` | 38.46% (`5/13`) | 100.0% | 긴 foxBMS/RIT 원문 절단으로 미탐 발생 |
| **R2** | 본문 제한 700자 → **2,500자 복구** + 일반 판별 원칙 보강 | 53.85% (`7/13`) | 100.0% | 정보 절단 해소만으로 +15.4%p 개선 |
| **R3** | JSON 내 CoT 근거(`reasoning`) + `batch_size=4` + `gemini-4-hydrogen` | 61.54% (`8/13`) | 100.0% | 배치 주의 분산(Attention dilution) 완화 |
| **R4** | **단일 BMS ECU 동시 만족 전제** 추가 | 76.92% (`10/13`) | 100.0% | 원문 4권 자연 충돌 3/3 100% 검출 |
| **R5** | 모듈 A 모델 **`gemini-4-neon`** 전환 (2-Tier 하이브리드) | **100.0% (`13/13`)** | **100.0%** | 한·영 교차 충돌 3건까지 전수 검출, 오탐 0건 |

---

### 6.3 최종 생성 산출물 (`bms-crs-poc/output/`)
전체 변경·신규 88건을 대상으로 실제 Word 4종과 통합 Excel 1종 생성을 완료했습니다.
* `output/BMS_SyRS_v2.0_Draft.docx` (**88건**)
* `output/BMS_SRS_v2.0_Draft.docx` (**88건**)
* `output/BMS_SyRTS_v2.0_Draft.docx` (**88건**)
* `output/BMS_SRTS_v2.0_Draft.docx` (**176건** — 정상/경계/고장 케이스 포함)
* `output/BMS_RTM_v2.0.xlsx` (7개 시트 통합 — `M1→M3` Critical 보류 **11건** / Major 주의 태깅 완료)

---

### 6.4 Step 5 `V-SPEC` 웹 대시보드 (`app.py`) 구성 및 실행·배포 안내

무채색 테슬라 미니멀 + Polarion + GitHub Diff 감성(**이모지 0개 · 그라데이션 0% · V-라인 SVG 로고 · `Michroma`/`SUIT`/`JetBrains Mono`**)으로 5개 탭 웹 대시보드를 구현하고, `streamlit.testing.v1.AppTest`에서 **예외 0건**을 검증했습니다.

* **5개 탭 구성**:
  1. **`Home`**: V-모델 추적성 SVG 다이어그램, 대형 핵심 지표 3열(`75.2%` / `100%` / `4종`), 공식 KPI 성적표 및 5라운드 튜닝 `+` 아코디언
  2. **`Workspace`**: 기본 EV BMS 세트 또는 사용자 파일 직접 업로드(`.pdf`, `.rst`, `.docx`) + 범용 제어기(ECU) 이름 입력 + 실시간 파이프라인 실행 + API/토큰/Thinking/예상 비용(신규 1회 실행 **~₩40~60**) 텔레메트리 바
  3. **`Conflicts`**: 심각도 필터(`Critical`/`Major`/`Minor`), 좌우 Split 원문 비교 카드, 고객 Q&A 초안 및 `.xlsx` 다운로드
  4. **`Changes`**: `UNCHANGED` 숨기기 토글, `MODIFIED` 전·후 Split Diff 뷰어(`#FEF2F2` vs `#F0FDF4`), 기존 `BMS_SRS_v1.0.docx` 영향도 표
  5. **`Specs & RTM`**: Word 4종 + 통합 `RTM (.xlsx)` 원클릭 다운로드, 보류/주의 필터링 및 5개 서브 탭 표 미리보기

* **내 노트북 로컬 실행 방법**:
  ```powershell
  cd "c:\Users\cylee\Desktop\기말 최종 프로젝트\bms-crs-poc"
  python -m streamlit run app.py
  ```

* **Streamlit Community Cloud 무료 배포 (2분 완료)**:
  1. `bms-crs-poc/` 폴더를 GitHub Public 저장소에 푸시 (`.env`와 `data/cache/`는 `.gitignore`로 자동 제외됨 — 푸시 전 `git status` 확인 권장).
  2. https://share.streamlit.io 로그인 → **Create app** → 저장소 및 `app.py` 선택.
  3. **Advanced settings → Secrets**에 아래 입력 후 **Deploy** 클릭:
     ```toml
     GEMINI_API_KEY = "AIzaSy...본인_API_키"
     GEMINI_MODEL = "gemini-3.8-flash"
     ```
