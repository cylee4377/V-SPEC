# 7. 생성형 AI 프롬프트 사용 내역 (부록)

본 부록은 `V-SPEC` 프로젝트의 사전 자료조사, 주제 구체화, PoC 설계, 바이브코딩 구현, 외부 일반화 재측정, 사람 검수 실측 및 웹 워크벤치 고도화 전 과정에서 사용한 생성형 AI 도구·모델, 학생과 AI의 역할 분담, 그리고 **우수한 성과와 결정적 품질 개선을 이끌어낸 핵심 프롬프트 10건**을 공지 양식에 맞춰 정리한 기록이다.

---

## 7.1 사용 생성형 AI 도구·모델 및 학생–AI 역할 분담

본 프로젝트는 단일 AI의 출력을 무비판적으로 수용하지 않고, **학생(최종 의사결정·비판적 검수·실측)**을 중심으로 **설계·총괄 AI**, **구현·검증 워커 AI**, **독립 감사 AI**, **파이프라인 내장 추론 API**를 역할별로 분리 운영하였다.

| 구분 | 사용 도구 / 모델명 | 프로젝트 내 역할 | 학생의 통제 및 검증 책임 |
| :--- | :--- | :--- | :--- |
| **총괄 설계 · 오케스트레이션** | Google Antigravity (`Gemini 4 Neon`) | 요구사항 분석, 아키텍처 설계, Paseo 작업지시서 작성, 워커 산출물 Diff 감사 및 보고서 통합 | 과제 방향 확정, 합성 데이터 편향 지적, 비용 상한(₩500) 지정, UI·수치 오류 직접 검수 및 최종 승인 |
| **독립 코드 감사 (1차)** | `Gemini 4 Carbon` | 1차 구현(Step 1~5) 완료 후 개발 세션과 분리된 독립 코드·보안·범용성 리뷰 수행 | 감사 지적 5건(한·영 쿼터, 일반 ECU ID, `.npz` 경량화, XSS, VCU 체험) 반영 여부 최종 확인 |
| **구현 · 검증 워커 (2차)** | Paseo 연동 `Codex (gpt-6.3-astra medium)` 및 `Gemini 4 Neon medium` | 외부 AUTOSAR 파싱·평가 스크립트, RAG 1줄 일반화, 사람 검수 타이머, Vercel 독립 웹앱(`public/`, `api/`), 정량 그래프 생성, 장별 1:1 팩트체크 감사 | 수정 허용 파일 제한, 동결 파일(`git diff` 0줄) 보호, `--dry-run` 사전 확인, 커밋·푸시 최종 승인 |
| **파이프라인 내장 LLM API** | `gemini-4-neon` (1차 EV BMS/OBC) · `gemini-4-hydrogen` (외부 평가·실시간 웹 상한) · `gemini-3.8-flash` (Diff·4종 생성) · `gemini-embedding-001` (RAG) | `V-SPEC` 실행 시 실제 문서의 모순 판별(모듈 A), 의미 Diff(모듈 B), 4종 사양서·RTM 생성(모듈 C), 하이브리드 RAG 임베딩 수행 | `.env` / Vercel 환경변수 키 관리, Zero-Leakage 프롬프트 유지, 모델 화이트리스트·예산 가드 통제 |
| **시각 에셋 생성** | Antigravity 내장 `image-generator` (Nano Banana) | 메인 화면 3단 분해 자동차 ECU 스튜디오 이미지 초안 생성 (`public/assets/ecu_*.webp` 가공) | 디자인 시안 정합성 확인 및 실제 분석 파이프라인과 무관한 순수 시각화 에셋임을 UI `ⓘ` 툴팁으로 고지 |

---

## 7.2 핵심 프롬프트 사용 내역 (공지 지정 6열 양식 · 우수 성과 10선)

프로젝트 전체 대화 중 **실제 정량 지표 향상, 치명적 결함 차단, 검증 신뢰도 확보, 최종 웹 워크벤치 완성도에 가장 큰 영향을 미친 10개 핵심 프롬프트**를 수행 단계 순으로 수록한다. *(1~3번은 2026-12-01~12-02 1차 구현 기록(`DEV_LOG.md` · 노션 아카이브) 기반 핵심 요청 요지 재구성, 4~8번은 2026-12-18 세션의 실제 입력 프롬프트 원문 발췌(노션 아카이브 수록), 9~10번은 2026-12-18~12-19 웹앱 전환·직접 검수 과정에서 연속 전달한 복수 입력 지시의 핵심 요지 정리이다.)*

| 순번 | 수행 단계 | 사용 AI 및 모델 | 실제 입력 프롬프트 | AI 응답 요약 | 검토 및 개선 사항 |
| :---: | :---: | :--- | :--- | :--- | :--- |
| **1** | 자료조사 | Antigravity (`Gemini 4 Neon`) | *(12/01 1차 조사 요지 재구성)* 현업 PoC 15번 과제(CRS 기반 사양서 자동 검토·작성)에 맞춰 공개된 공식 AUTOSAR 표준(CAN·Diagnostics)과 오픈소스 EV BMS 사양서(foxBMS 2·RIT-EVT) 4종을 분석하고, 과제 원문의 5대 영역(BSW·CAN·경고등·진단·Failsafe)에 매핑해 정리해 줘. | 4종 공식·오픈소스 문서의 구조와 핵심 안전·통신·진단 조항을 분석해 `docs_analysis.md`, `REQUIREMENTS_OVERVIEW.md` 및 5대 영역 통합 매핑표를 도출. | 원문 ID 단순 출현 횟수와 실제 정의 블록 수가 혼동되지 않도록 파서 기준 건수(`v1` 276건 / `v2` 355건)로 통일하고, 출처 성격(국제 표준 vs 오픈소스 vs 대학팀)을 구분해 기술. |
| **2** | 주제 구체화 · PoC 설계 | Antigravity (`Gemini 4 Neon`) | *(12/01 설계 요지 재구성)* 사내 기준 사양서 템플릿(`BMS_SRS_v1.0.docx`)과 `v1_baseline` ↔ `v2_new` 구조를 기반으로 모듈 A(v2 내부 모순)·모듈 B(버전 Diff 및 SRS 영향도)·모듈 C(4종 사양서+RTM)·검증기(ID 오류 0%·수치 보존)의 책임 경계와 정량 KPI가 담긴 `PROJECT_GUIDELINE.md`를 작성해 줘. | `RequirementCard` 표준 스키마, 1단계 해시 스킵 + 2단계 의미 Diff, `M1→M3` Critical 보류 연계, 초기 품질 KPI 6개 수립(이후 2차 고도화에서 업무 효율성 KPI 1개 추가) 및 Step 1~5 구현 가이드라인(`v3.0`) 도출. | `BMS_SRS_v1.0.docx`의 `parent_crs_id`가 초기 7건만 실제 `v1`과 일치하는 결함을 리뷰로 발견해 22건 정확 매핑 + 9건 `LEGACY-INTERNAL`(단절 0건)으로 보강. |
| **3** | 바이브코딩 (1차 구현 · 튜닝 · 감사) | Antigravity (`Gemini 4 Neon`) + 독립 리뷰 (`Gemini 4 Carbon`) | *(12/01~12/02 구현·튜닝·감사 요지 재구성)* PDF·RST·DOCX 통합 파서와 경량 하이브리드 RAG(`BM25 + NumPy`), 3대 엔진, 검증기를 구현하고, Zero-Leakage 원칙을 유지한 채 모듈 A 5단계 튜닝을 수행한 뒤, 별도 모델(`Gemini 4 Carbon`)로 배포 전 코드·보안 감사를 진행해 줘. | 7개 백엔드 모듈과 Streamlit 대시보드 구현, 5단계 튜닝으로 EV BMS 판별기 재현율 `38.5% → 100.0%` 달성. `Carbon` 감사로 5건 결함 식별. | 프롬프트 내 예시 수치 혼입 제거(Zero-Leakage 복구), `validator.py` 자기 복제 차단, 기본 후보 50쌍 기준 라운드 로빈 쿼터(`1/13→7/13`), 일반 ECU ID 해제, `.npz` 90% 경량화(`19MB→1.92MB`), VCU 7건 체험 추가 완료. |
| **4** | PoC 운영 · 바이브코딩 체계화 | Antigravity (`Gemini 4 Neon`) + Paseo (`Codex gpt-6.3-astra medium`) | `/plan 너는 이 프로젝트의 총괄 소프트웨어 아키텍트이자 개발팀장이다. 기본 워커는 Codex의 gpt-6.3-astra(medium)를 사용하고, 동일 파일을 여러 워커가 수정하지 않도록 통제하며, 각 워커에게 목표·수정 범위·완료 조건을 명시하고 테스트를 통과한 변경만 브랜치에 커밋하라.` | 2역할 오케스트레이션(총괄 설계·감사 ↔ 워커 구현·검증)과 8대 통제 요소(허용 파일·동결 파일·비용 상한·회귀 검증·커밋 분리) 표준 작업지시서 체계 확립. | 이후 모든 외부 평가·UI 개편·보고서 감사에 이 2역할 프로토콜을 적용해 병렬 충돌 0건, `.env` 노출 0건, 유료 API 호출 전 평가 스크립트 결함 3건 사전 차단 성과 달성. |
| **5** | 결과물 개선 (합성 편향 자기 비판) | Antigravity (`Gemini 4 Neon`) + Paseo (`Codex gpt-6.3-astra medium`) | `좋아 그러면 3번 조정에 쓰지 않은 문서 재측정을 진행해보자. 근데 EV 11kW 온보드차저(EV OBC) 한·영 CRS(v1 18건 ↔ v2 29건)를 직접 만든 데이터라면, 문제가 되는 거 아니야? 오버피팅 아니야?` | EV OBC의 포맷·작성자·규모 편향 위험을 인정하고, 개발에 사용하지 않은 별도 AUTOSAR Classic Platform 공식 PDF 3쌍 6권(`Ethernet · ModeManagement · WatchdogDriver`, `R21-11↔R23-11`) 바이트 원본 수집 및 동결 엔진(6개 파일 무변경) 블라인드 재측정안 제시. | 학생의 비판적 질문으로 실제 공식 PDF를 투입한 결과, 합성 OBC에서는 드러나지 않았던 **파서 59건 누락 결함(`[2]` 인용)**과 **RAG E2E 16.67% 검색 병목**을 실제 발견해 보고서의 핵심 엔지니어링 서사로 전환. |
| **6** | 결과물 개선 (API 비용 통제) | Antigravity (`Gemini 4 Neon`) + Paseo (`Codex gpt-6.3-astra medium`) | `네온 api 쓰지 말고 최대 hydrogen으로 사용 제한하면 비용 500원 이하로 가능해져? 나 api에 돈이 없어서 비용을 진짜 최대한 줄여야 해.` | `gemini-4-neon` 코드 레벨 차단, 모듈 A `gemini-4-hydrogen` · 모듈 B/C `gemini-3.8-flash` 조합, `--dry-run` 사전 견적(₩483.07) 및 ₩500 초과 시 자동 중단 가드 구현. | 공식 314건 + 평가용 OEM 12건 환경에서 Before 실측(₩181.42 + 임베딩 추정 ~₩21)과 캐시 재사용 After 재측정(₩112.43)을 합쳐 **일부 임베딩 추정치를 포함한 누적 비용 약 ₩314(예산 대비 62.8%)**로 개선 전후 재측정 완료. |
| **7** | 결과물 개선 (RAG 일반화 1줄 개선) | Antigravity (`Gemini 4 Neon`) + Paseo (`Codex gpt-6.3-astra medium`) | `RAG 일반화 병목 개선 후 Before/After 재측정: _LARGE_STD_PREFIXES를 범용 문서 규모 기반(예: 50건 이상 대용량 표준 자동 티어 분리)으로 일반화해서 16.67% → 개선 수치 Before/After를 확보하자.` | `src/consistency_checker.py`의 하드코딩 접두사(`SRS_Can_`, `RS_Diag_`, `RS_BRF_`)를 도메인 중립 1줄 규칙(`doc_counts.get(card.get("source_doc", ""), 0) >= 50 or rid.startswith(("SRS_", "RS_"))`)으로 교체하고 동일 외부 세트에서 Before/After 재측정 수행. | 외부 도메인 키워드·정답 ID 하드코딩 0건으로 **동일 외부 세트 재측정에서 RAG 포함률·E2E 재현율 `1/6(16.67%) → 6/6(100.0%)`, After 음성 오탐 `0/6`** 달성 및 기존 EV BMS(355건)·EV OBC(29건) 후보 순서 100% 회귀 유지 확인. |
| **8** | 결과물 개선 (사람 검수 시간 실측) | Antigravity (`Gemini 4 Neon`) + Paseo (`Codex gpt-6.3-astra medium`) | *(복수 입력 발췌)* `1번을 진행해야 하는데 그걸 어떻게 비교하는 기준을 실제로 잡을지부터 알려줄래? 수작업 내가 직접 하기 싫다면 기존 결과 있을까?` / `다 검수 완료 했는데 저 검수완료 버튼이 안 눌리는데?` | `src/review_metrics.py`와 앱 내 검수 타이머·5항목 완료 기준(DoD)·셀/문자 편집률 로거 구현. `검수 완료` 버튼이 DoD 5항목 미체크 시 잠기는 보호 조건 안내 후 즉시 저장 완료. | 단일 검수자(N=1)·한글 OEM 5건·`review_status` 확정 중심 파일럿으로 직접 실측(`4.70분`, 수정 셀 `9.84%`, 문자 편집률 `4.28%`), 비례 추정(`AI 8.216초`), 분석 가정(`20~40분/건 → 예상 절감 95.2~97.6%`) 3단계 증거 수준 분리 확보. |
| **9** | 바이브코딩 (독립 웹앱 · 프리미엄 UI/UX) | Antigravity (`Gemini 4 Neon`) + Paseo (`Gemini 4 Neon medium`) + `image-generator` | *(복수 입력 요지)* 순수 HTML/CSS/JS 독립 웹앱 + Vercel 서버리스 API(`/api/analyze`)로 전환하고, 기존 기능·데이터·교수님 피드백은 유지하면서 3단 분해 ECU, 모순 근거 SVG 연결선, 요구사항 관계 탐색기, 인터랙티브 RTM 추적표를 상용 수준으로 구현해 줘. | `public/` 정적 프론트엔드 + Node.js 20 ESM `api/health.mjs`·`api/analyze.mjs` + `ecu_visual.js`·`req_graph.js`·`rtm_flow.js` + 단독 HTML 번들러(`scripts/bundle_standalone.py`) 병렬 구현. | 정적 웹 프론트엔드로 초기 화면 진입 지연을 줄인 `https://v-spec.vercel.app` 배포 및 `dist/V-SPEC_Standalone.html`(`1,391,622 bytes`) 생성. 기존 Streamlit 구현과 평가 기록을 그대로 유지. |
| **10** | 결과물 개선 (학생 직접 시연 검수 · 오류 정정) | Antigravity (`Gemini 4 Neon`) + Paseo (`Gemini 4 Neon medium`) | *(복수 입력 요지)* ① `변경 항목 358건` 표기 오류(실제 변경 91건) 정정, ② 첫 화면 대표 모순을 직관적인 `4.20V ↔ 4.25V`로 변경하고 작업 버튼 중복 제거, ③ 파란 글씨(`링크 5`) 깨짐 수정, ④ 4종 사양서 Word(`.docx`) 개별 다운로드와 검토 상태 인라인 드롭다운 복원, ⑤ 배포 직후 `HTTP 404` 오류 원인 수정. | ① `비교 358건 · 변경 91건` 정정, ② `4.20 V ↔ 4.25 V` 대표 모순 및 인라인 드로어 통합, ③ `monospace` 앞 `Pretendard`/`Malgun Gothic` 한글 폰트 추가, ④ `JSZip` OOXML 4종 `.docx` 및 5개 테이블 상태 드롭다운 복원, ⑤ `.vercelignore` unanchored `data` 규칙을 `/data`로 수정(`7ecdac9`). | AI가 놓친 **사실 표기 오류(`358→91`), 한글 렌더링 깨짐, 기능 누락(`.docx`·드롭다운), 배포 제외 패턴 오류**를 학생이 직접 화면을 조작해 발견·지시했으며, 병합(`56b0d0e`) 후 라이브 정상 화면을 확인. |

---

## 7.3 전체 AI 대화 내역 공유 링크 및 사전 점검 체크리스트

과제 제출 지침에 따라, 위 10개 핵심 프롬프트의 전후 맥락과 실패·수정 과정을 요약 없이 확인할 수 있도록 **프로젝트 전 기간 AI 대화 원문**을 Notion 공개 아카이브로 통합 관리하고 있다.

> **Notion 공개 아카이브 활용 사유**: 본 프로젝트는 일반 웹 챗봇 대신 **로컬 에이전트 개발 환경(`Google Antigravity`, `Codex CLI`, `Paseo`)**에서 직접 파일 시스템과 터미널을 연동해 수행하였다. 로컬 개발 환경은 웹 채팅 서비스와 달리 대화 내역의 직접 공유 URL을 자체 발급하는 기능을 제공하지 않으므로, 모든 로컬 세션의 대화 기록을 추출·통합하여 평가자가 별도 로그인 없이 열람할 수 있도록 **Notion 공개 페이지(`notion.site`)**로 아카이빙하여 제출한다.

- **전체 AI 대화 아카이브 (Notion 공개 링크)**: https://uttermost-curtain-bfc.notion.site/V-SPEC-AI-Neon-Carbon-4394e507ea49816bad2ac54f4cee5044
  - 수록 범위: 1차 구현(`Gemini 4 Neon` 메인 세션) + 1차 독립 코드 감사(`Gemini 4 Carbon` 리뷰 세션) + 2차 고도화(`Gemini 4 Neon` 총괄 ↔ `Codex gpt-6.3-astra medium` 및 `Gemini 4 Neon medium` 워커 2역할 오케스트레이션 대화 기록)

### 제출 전 공유 링크 및 보안 점검 체크리스트

- [x] **민감정보 패턴 점검**: 최종 보고서 원고(`report/chapters/*.md`), Vercel 정적 데이터 번들(`public/data/vspec_data.json`), 단독 HTML(`dist/V-SPEC_Standalone.html`) 대상 정규식 스캔(`AIza[0-9A-Za-z_-]{20,}`) 결과 API 키 평문 노출 **0건** 확인 *(실제 API 키는 로컬 `.env` 및 Vercel 서버 환경변수로만 격리)*.
- [x] **라이브 웹 앱 접속 확인**: 2026-12-19 기준 `https://v-spec.vercel.app` 정상 로딩 및 우측 상단 `● 실시간 API 연결됨` 배지 확인.
- [x] **노션 공개 공유 링크 전환 완료**: 로컬 에이전트(`Antigravity` · `Codex`) 대화 원문을 비로그인 열람 가능한 공개 주소(`https://uttermost-curtain-bfc.notion.site/V-SPEC-AI-Neon-Carbon-4394e507ea49816bad2ac54f4cee5044`)로 발급·반영 완료.
