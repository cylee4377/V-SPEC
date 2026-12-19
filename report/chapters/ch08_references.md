# 8. 참고자료 및 제출 링크

## 8.1 1차 개발·검증용 공개 표준 및 오픈소스 입력 문서 (EV BMS 도메인)

| 구분 | 문서명 | 발행 기관 / 프로젝트 | 적용 버전 (`v1` → `v2`) | 저장소 내 경로 및 공식 출처 |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Requirements on CAN (`AUTOSAR_SRS_CAN`) | AUTOSAR Consortium (Classic Platform) | `R21-11` → `R23-11` (71p) | `data/v1_baseline/1_AUTOSAR_SRS_CAN_v1.pdf`<br/>`data/v2_new/1_AUTOSAR_SRS_CAN_v2.pdf`<br/>공식 포털: https://www.autosar.org/ |
| **2** | Requirements on Diagnostics (`AUTOSAR_RS_Diagnostics`) | AUTOSAR Consortium (Foundation) | `R21-11` → `R23-11` (76p) | `data/v1_baseline/1_AUTOSAR_RS_Diagnostics_v1.pdf`<br/>`data/v2_new/1_AUTOSAR_RS_Diagnostics_v2.pdf`<br/>공식 포털: https://www.autosar.org/ |
| **3** | foxBMS 2 Core Software Specifications | Fraunhofer IISB (foxBMS 2 Open Source) | `v1.5.0` → `master` (2026-12-01 수집) | `data/v1_baseline/2_foxBMS2_Core_Specs_v1.rst`<br/>`data/v2_new/2_foxBMS2_Core_Specs_v2.rst`<br/>공식 사이트: https://foxbms.org/ |
| **4** | RIT-EVT DEV1 BMS Software Requirements Specification | Rochester Institute of Technology EV Team | `Rev 2` *(v2 신규 합류)* | `data/v2_new/3_RIT_EVT_BMS_SRS_v2.rst`<br/>IEEE SRS 템플릿 기반 공개 BMS 펌웨어 사양 |
| **5** | 사내 기준 사양서 및 평가용 OEM 추가 CRS | 본 프로젝트 PoC 구축 자산 | `BMS_SRS_v1.0.docx` (v1.2, 31건)<br/>`4_OEM_Override_CRS_v2.docx` (16건) | 루트 `BMS_SRS_v1.0.docx`<br/>`data/v2_new/4_OEM_Override_CRS_v2.docx` |

---

## 8.2 2차 외부 일반화 검증용 공식 AUTOSAR PDF 6권 (원본 URL · 크기 · SHA-256)

개발·튜닝에 사용하지 않은 별도 AUTOSAR Classic Platform 모듈 3쌍(6권)의 공식 원본 출처와 바이트 무결성 해시(`data/holdout_external/SOURCES.md` 기준)는 아래와 같다.

| 모듈 | 릴리즈 | 파일명 및 공식 원본 URL | 크기 (Bytes) | SHA-256 해시 | 최종 파싱 건수 |
| :--- | :---: | :--- | :---: | :--- | :---: |
| **Ethernet** | `R21-11` | `AUTOSAR_SRS_Ethernet.pdf`<br/>https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_Ethernet.pdf | 365,775 | `ae3b295ded5b06df79c168103497c457628b2a9c801bfe14d2b0cef9591861ed` | 145건 |
| **Ethernet** | `R23-11` | `AUTOSAR_CP_SRS_Ethernet.pdf`<br/>https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_Ethernet.pdf | 427,218 | `265d0e6ee9a539fd292948a69f4d0d37e14a9dc544c0bd17c70c1f161e91b91f` | 166건 |
| **ModeManagement** | `R21-11` | `AUTOSAR_SRS_ModeManagement.pdf`<br/>https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_ModeManagement.pdf | 842,199 | `5043d5fd98c4c800d53ea38fc6c1599008b581315e9646e28847b150cb481c67` | 138건 *(보완 전 79건)* |
| **ModeManagement** | `R23-11` | `AUTOSAR_CP_SRS_ModeManagement.pdf`<br/>https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_ModeManagement.pdf | 860,882 | `a202f09c9df4e260ba8c614468096ed8f691bc3add5057a456feda69423fa059` | 138건 |
| **WatchdogDriver** | `R21-11` | `AUTOSAR_SRS_WatchdogDriver.pdf`<br/>https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SRS_WatchdogDriver.pdf | 100,621 | `272bf9f80588996725d73319958340c6cc2646a6d48035bbd30a378c7cf2fa99` | 10건 |
| **WatchdogDriver** | `R23-11` | `AUTOSAR_CP_SRS_WatchdogDriver.pdf`<br/>https://www.autosar.org/fileadmin/standards/R23-11/CP/AUTOSAR_CP_SRS_WatchdogDriver.pdf | 109,392 | `05196e7a4a249f350a938394a844b8da1ba6533d00919e88feb863226cdcd56c` | 10건 |

*(참고: SHA-256 해시는 수신 파일 기준이며, 다운로드 환경의 인증서 체인 오류로 `autosar.org` 호스트의 TLS 인증서 검증을 생략하였다(`data/holdout_external/SOURCES.md`). 외부 Track 2 교차 모순 평가에 결합한 평가용 한국어 가상 OEM 요구서 12건은 `data/holdout_external/v2_overlay/4_OEM_Gateway_Override_v2.docx`에 별도 분리 보관하였다.)*

---

## 8.3 참조 국제 표준 · 과제 문서 및 주요 소프트웨어 스택

1. **강의 과제 기준 문서**: *인공지능이해 PoC 과제 후보 15선* — 15번 「고객요구사양서(CRS) 기반 사양서 자동 검토·작성」 (`인공지능이해_PoC과제후보_15선.pdf`).
2. **ISO 26262**: *Road vehicles — Functional safety* (자동차 전기·전자 시스템 기능안전 및 ASIL 등급·양방향 요구사항 추적 기준 참조).
3. **Automotive SPICE (ASPICE)**: VDA QMC Process Assessment Model (V-모델 `SYS.2 / SWE.1 / SYS.5 / SWE.6` 사양·시험 및 추적성 체계 참조).
4. **주요 오픈소스 라이브러리 및 배포 플랫폼**:
   - Python 백엔드·평가: `google-genai`, `pypdf` (`7.2.0`), `python-docx`, `openpyxl`, `rank-bm25`, `numpy`, `altair`, `streamlit`
   - 독립 웹 워크벤치·서버리스 배포: Vercel (`Node.js 20 ESM` Serverless Functions), `JSZip` (클라이언트 OOXML `.docx` 생성), `SheetJS` (통합 `.xlsx` 생성)

---

## 8.4 최종 프로젝트 제출물 및 확인 링크

| 제출 / 확인 항목 | 경로 또는 URL | 비고 |
| :--- | :--- | :--- |
| **라이브 웹 워크벤치 (주 제출 결과물)** | https://v-spec.vercel.app | 브라우저에서 즉시 접속 가능, 실시간 AI 분석 기능 제공 *(배포 기준 커밋 `56b0d0e`)* |
| **단독 실행 HTML 배포판 (오프라인 백업)** | `dist/V-SPEC_Standalone.html` (`1,391,622 bytes`) | 브라우저 더블클릭만으로 핵심 검토 화면·데이터·ECU 시각화 열람 가능 |
| **기존 Streamlit 프로토타입 (병행 유지)** | https://v-spec.streamlit.app | 1차 배포 웹 대시보드 보존 |
| **GitHub 소스코드 및 평가 기록 저장소** | https://github.com/cylee4377/V-SPEC | 파서·엔진·평가 스크립트·정답지·실측 로그(`eval/`) 및 개발 로그(`DEV_LOG.md`) 공개 |
| **전체 생성형 AI 대화 아카이브** | https://uttermost-curtain-bfc.notion.site/V-SPEC-AI-Neon-Carbon-4394e507ea49816bad2ac54f4cee5044 | 로컬 환경(`Antigravity`·`Codex`·`Paseo`)의 자체 공유 링크 미지원으로 Notion 공개 페이지에 전 기간 대화 원문 아카이빙 |
| **제출물 ① 보고서 PDF 제출처** | `inu.fact@gmail.com` | `V-SPEC_최종_결과보고서.pdf` 이메일 송부 (기한: `2026-12-20 23:59`) |
| **제출물 ② 바이브코딩 결과물 게시처** | https://padlet.com/kcm0728_c6df/1-s025yxp5141eq60rnyi7 | 소속(`전기공학전공`) · 학번(`2022046935`) · 성명(`이충연`) · 주제 및 라이브 URL 게시 |
