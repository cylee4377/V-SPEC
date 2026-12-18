# 4. PoC 문서 및 AI 작업지시서

## 4.1 시스템 아키텍처 및 기술 스택 결정 근거

### 4.1.1 전체 시스템 아키텍처

`V-SPEC`은 **Python 기반 오프라인·평가·문서 생성 백엔드(`src/`)**와 **Vercel 기반 독립 웹 프론트엔드·서버리스 API(`public/`, `api/`)**가 공통 요구사항 카드 스키마(`RequirementCard`)와 검증 데이터 번들(`vspec_data.json`)을 공유하는 이중 구조로 설계하였다. 이를 통해 대용량 오프라인 정량 평가(355건 · 326건)의 재현성을 유지하면서도, 실제 사용자가 브라우저에서 대기 시간(콜드 스타트) 없이 빠르게 검토·편집·실시간 AI 체험을 수행할 수 있도록 하였다.

![그림 4-1. V-SPEC 전체 시스템 아키텍처 및 데이터 흐름도](../assets/fig04_system_architecture.png)

> **[그림 4-1]** `V-SPEC` 전체 시스템 아키텍처. 통합 파서·1단계 해시 필터·2-Tier Gemini 추론·경량 하이브리드 RAG·결정론적 검증기 및 Vercel 웹 워크벤치 연동 구조를 나타낸다.

### 4.1.2 표준 요구사항 스키마 (`RequirementCard`) 및 사내 기준 템플릿

포맷이 상이한 PDF(AUTOSAR), RST(foxBMS 2 · RIT-EVT), DOCX(사내 기준서 및 고객 추가 사양서)를 동일 파이프라인에서 처리하기 위해 `src/parser.py`는 모든 요구사항을 **14개 필드의 표준 JSON 객체(`RequirementCard`)**로 정규화한다.

| 필드 그룹 | 핵심 필드명 | 파이프라인 내 역할 |
| :--- | :--- | :--- |
| **식별·출처** | `req_id`, `source_doc`, `version`, `section`, `status` | 버전 간 1:1 매칭, 공식 폐기(`obsolete`) 구분, `RTM` 원본 추적 |
| **분류·안전** | `domain`, `asil`, `parent_crs_id`, `trace_refs` | 5대 영역(`BSW·CAN·경고등·진단·Failsafe`) 매핑 및 상위 요구사항 바인딩 |
| **본문·수치** | `title`, `description`, `parameters`, `verification` | 의미 비교·모순 추론 입력 및 `validator.py` 핵심 수치 보존 검증 기준 |
| **고속 필터** | `normalized_hash` | 하이픈 줄바꿈·특수 기호·공백 노이즈 제거 후 생성한 `SHA-256`(16자) 해시 |

사내 기준 사양서 템플릿인 `BMS_SRS_v1.0.docx`(Baseline v1.2, 31개 요구사항)는 `Req ID`, `상위 CRS ID`, `세부 항목`, `요구사항 내용`, `파라미터 / 조건`, `ASIL`, `검증 방법`, `출처 레퍼런스`의 **8열 통일 구조**(영역은 섹션 Heading으로 구분)를 가지며, 모듈 B의 기존 SRS 영향도 비교 기준선이자 모듈 C의 4종 Word 사양서 출력 양식 기준으로 활용된다.

### 4.1.3 핵심 기술 스택 및 설계 트레이드오프 결정 근거

| 구성 영역 | 채택 기술 | 검토 대안 대비 채택 근거 |
| :--- | :--- | :--- |
| **문서 파싱** | `pypdf` + Python 정규식(`.rst`) + `python-docx` | 유료 클라우드 OCR 대비 비용 ₩0, AUTOSAR 공식 ID 블록(`[SRS_*]`/`[RS_*]`)과 표 구조를 결정론적으로 재현 가능 |
| **하이브리드 RAG** | `rank-bm25` + `numpy` (`float16 .npz` 임베딩) | `ChromaDB` 등 무거운 벡터 DB는 클라우드 무료 배포 환경에서 SQLite·네이티브 빌드 충돌 위험이 크며, 300~1,000건 규모에서는 NumPy 코사인 유사도 + BM25 결합이 의존성·용량(90% 절감)·속도 면에서 최적 |
| **LLM 및 비용 통제** | `google-genai` JSON Structured Output + `data/cache/` SHA-256 로컬 캐시 | 자유 텍스트 파싱 오류를 차단하기 위해 JSON 스키마 출력 강제. 개발·검증 시에는 작업 난이도에 따라 2-Tier 모델(`gemini-4-neon`/`gemini-4-hydrogen` + `gemini-3.8-flash`)을 분리하고, 외부 평가 시 예산 상한(₩500) 및 모델 화이트리스트 가드를 코드로 강제 |
| **웹 워크벤치 및 배포** | 순수 HTML/CSS/JS + Vercel Node.js 20 ESM 서버리스 API(`api/analyze.mjs`, `api/health.mjs`) + 단독 HTML 번들(`scripts/bundle_standalone.py`) | 초기 프로토타입은 `Streamlit`(`app.py`)으로 신속 구현하였으나, 위젯 디자인 제약과 무료 호스팅 콜드 스타트 한계를 해소하기 위해 프론트엔드를 독립 웹앱(`https://v-spec.vercel.app`)으로 전환. `JSZip`·`SheetJS`로 브라우저 내 `.docx` 4종·`.xlsx` 생성을 지원하고, `.env`/Vercel 환경변수로 API 키 노출을 원천 차단 |
| **사람 검수 계측** | `src/review_metrics.py` + 웹 인라인 타이머 & `eval/human_review_log.json` | AI 생성 시간과 사람 검수·수정 시간을 분리 기록하고, 시작 전 스냅샷 대비 셀/문자 편집률을 자동 산출하여 객관적 증빙 확보 |

---

## 4.2 생성형 AI 작업지시서의 구조화 및 품질 통제 전략

본 프로젝트는 단일 프롬프트로 코드를 한 번에 생성하는 방식을 피하고, 프로젝트 단계에 따라 **생성형 AI 작업지시서와 협업 통제 구조를 2단계로 진화**시켰다.

1. **1차 구현 단계 (단일 에이전트 + Zero-Leakage 검증 프롬프트 + 독립 AI 감사)**:
   - `PROJECT_GUIDELINE.md`(v3.0)에 모듈 경계·입출력 스키마·KPI 목표치를 먼저 명문화한 뒤 단계별(Step 1~5)로 구현하였다.
   - 모듈 A·B·C 내부 프롬프트에는 정답 충돌 예시나 특정 평가 수치를 절대 넣지 않는 **Zero-Leakage 원칙**을 적용했고, 구현 직후 별도 모델(`Gemini 4 Carbon`)에 독립 코드 리뷰를 맡겨 하드코딩·편향·보안 결함을 교정하였다.
2. **2차 고도화 단계 (Paseo 기반 2역할 오케스트레이션 + 작업지시서 표준화)**:
   - 교수님 1차 피드백 반영(외부 공식 AUTOSAR 재측정, RAG 일반화, 사람 검수 타이머, Vercel 전면 UI 개편) 단계부터는 **총괄 아키텍트(설계·범위 통제·Diff 감사·테스트)**와 **구현 워커(`Codex gpt-6.3-astra medium` 및 `Gemini 4 Neon medium`)**를 분리 운영하는 2역할 오케스트레이션 체계를 도입하였다.

![그림 4-2. 생성형 AI 작업지시서 품질 통제 및 2역할 오케스트레이션 루프](../assets/fig04_paseo_orchestration.png)

> **[그림 4-2]** 8대 통제 요소를 반영한 작업지시서 작성 → 워커 구현·단위 검증 → 총괄 아키텍트 Diff·브라우저 감사 → 테스트 통과 시 커밋의 반복 통제 루프.

### 4.2.1 작업지시서 8대 품질 통제 요소

AI 워커가 지시 범위를 벗어나 동결된 평가 코드를 임의로 수정하거나 과도한 API 비용을 소모하는 위험을 차단하기 위해, 모든 작업지시서에 아래 8가지 통제 항목을 필수 명시하였다.

| 통제 번호 | 통제 항목 | 작업지시서 내 적용 규칙 | 실제 사고 예방 효과 |
| :---: | :--- | :--- | :--- |
| **1** | **목표 및 맥락 한정** | 작업 단위별 단일 목표와 필요한 최소 파일 맥락만 전달 | 불필요한 전체 코드 재작성 방지 |
| **2** | **수정 허용 파일 화이트리스트** | 생성·수정 가능한 정확한 파일 경로 목록 명시 | 병렬 워커 간 파일 충돌 0건 유지 |
| **3** | **동결(Frozen) 파일 보호** | 블라인드 평가 대상 엔진 6개 파일 및 기존 데이터 수정 금지 | 평가 공정성 훼손(`git diff` 0줄) 보장 |
| **4** | **API 비용·모델 가드** | 최대 모델 상한(`gemini-4-hydrogen`), `neon` 차단, ₩500 예산 초과 시 자동 중단 및 `--dry-run` 의무화 | 외부 평가(공식 314건 + 평가용 OEM 12건) 누적 비용 약 ₩314(일부 임베딩 추정치 포함) 내 통제 |
| **5** | **완료 조건 수치화** | 회귀 일치 건수(`662/662`), `AppTest` 예외 0건, JS 콘솔 에러 0건 등 정량 기준 제시 | 모호한 “완료” 보고 차단 |
| **6** | **독립 코드 리뷰·감사** | 워커 완료 직후 총괄이 `git diff`·실제 실행·브라우저 캡처로 교차 검수 | 유료 API 실행 직전 평가 스크립트 치명 결함 3건 사전 차단 |
| **7** | **회귀 테스트 의무화** | 신규 개선 시 기존 EV BMS(355건)·EV OBC(29건) 결과 무결성 대조 | 일반화 수정 후 기존 성능 퇴행 0건 확인 |
| **8** | **Git 커밋·푸시 승인 분리** | 워커의 직접 커밋·푸시 금지, 총괄 검증·시크릿 스캔 완료 후 작업 브랜치 커밋 | `.env` 키 유출 0건 및 롤백 가능 이력 확보 |

### 4.2.2 실제 사용한 AI 작업지시서 핵심 요지 발췌 (2건)

실제 프로젝트 고도화 과정에서 Paseo 워커에 전달한 작업지시서 중, **외부 데이터 검증 공정성**과 **Zero-Leakage 일반화 개선**을 통제한 핵심 지시서 2건의 실제 요지를 발췌하여 수록한다.

#### [작업지시서 발췌 1] 외부 공식 AUTOSAR PDF 파서 보완 · 블라인드 정답지 · 비용 가드 구현 지시 (Step 2B)

```text
[목표]
브랜치 feat/real-external-holdout에서 (1) ModeManagement 구판 숫자 인용([2], [4]) 누락
59건 복구를 위한 파서 정규식 1줄 보완, (2) Track 1/2 블라인드 정답지 확정,
(3) 예산 ₩500 상한 가드가 포함된 외부 평가 스크립트 구현 및 --dry-run 검증을 완료한다.

[허용 수정 범위]
- 수정: src/parser.py (제목 패턴 숫자 인용 허용 1줄만 수정)
- 생성: eval/external_holdout_ground_truth.json, eval/run_external_holdout_eval.py,
        data/holdout_external/v2_overlay/4_OEM_Gateway_Override_v2.docx

[동결 및 절대 금지]
- 동결 6개 파일(rag_store.py, consistency_checker.py, diff_analyzer.py,
  spec_generator.py, validator.py, llm_client.py) 수정 절대 금지 (git diff 0줄 유지)
- 유료 Gemini API 실제 호출 금지 (이번 턴은 --dry-run 검증만 수행, 실제 비용 ₩0)
- 평가 모델 상한: 모듈 A 최대 gemini-4-hydrogen, 모듈 B·C gemini-3.8-flash (neon 차단)
- git commit / git push 금지

[완료 조건]
1. 기존 EV BMS 662/662건(v1 276 + v2 355 + baseline_srs 31) 전체 JSON 필드 100% 회귀 일치
2. ModeManagement R21-11 파싱 건수 79건 → 138건(+59건) 복구 확인
3. --dry-run 예상 비용 ₩500 이하 확인 및 ₩500.01 가상 견적 자동 중단 테스트 통과
```

#### [작업지시서 발췌 2] Zero-Leakage 기반 RAG 후보 우선순위 일반화 개선 지시 (Step 6.4)

```text
[목표]
브랜치 feat/rag-priority-generalization에서 Track 2 E2E 모순 재현율 병목(16.67%)의
원인인 src/consistency_checker.py의 모듈별 하드코딩(_LARGE_STD_PREFIXES)을
도메인 비종속 범용 규칙으로 일반화하고 오프라인 회귀 검증을 완료한다.

[수정 규칙 — Zero-Leakage 강제]
- 특정 외부 모듈명(Eth, ModeMgm, Wdg) 또는 평가 정답 ID 하드코딩 절대 금지
- 문서 규모(>= 50건) 또는 범용 AUTOSAR 표준 접두사("SRS_", "RS_") 기반 구조 규칙으로 교체
- 프롬프트 문구, 유사도 점수 공식, 임계치, check_consistency() 추론 로직 변경 절대 금지

[완료 조건 (실제 API 호출 0회 · 비용 ₩0)]
1. 기존 EV BMS(355건) 후보 50쌍 및 EV OBC(29건) 후보 50쌍: 수정 전후 순서 포함 100% 동일
2. 외부 AUTOSAR Track 2(공식 314건 + 평가용 OEM 12건 = 326건, max_pairs=36) 오프라인 RAG 양성 후보 포함률 Before(1/6) 대비 개선 수치 측정
3. Before 기준선(eval/external_holdout_before_metrics.json) 원본 해시 보존 및 보고서 자동 비교 섹션 추가
```

위와 같이 작업지시서를 **단순 요청문이 아니라 검증 가능한 엔지니어링 명세서** 형태로 구조화함으로써, 생성형 AI의 빠른 구현 속도를 활용하면서도 평가 데이터의 오염(Data Leakage), 비용 폭증, 기존 기능 퇴행을 체계적으로 통제할 수 있었다.
