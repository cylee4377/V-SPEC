# 2. 사전 자료조사

본 장에서는 자동차 제어기 사양 개발 프로세스와 국제 표준 요구사항 문서를 사전 조사하여, 생성형 AI에 제공할 도메인 맥락과 입력 데이터의 구성을 체계적으로 정립하였다.

---

## 2.1 자동차 제어기 V-모델 사양 체계와 요구사항 공학 기준

자동차 전장 소프트웨어 개발은 **ISO 26262**(자동차 기능안전 국제 표준)와 **Automotive SPICE(ASPICE)** 프로세스 평가 모델을 기반으로 **V-모델(V-Model)** 절차를 따른다. 좌측 하향 단계에서 고객 요구사항을 시스템·소프트웨어 설계 사양으로 구체화하고, 우측 상향 단계에서 각 개발 계층에 대응하는 시험 사양을 통해 요구사항 충족 여부를 검증하며 요구사항과 시험 항목 간 양방향 추적 관계를 관리한다.

| 계층 약어 | 정식 명칭 | 역할 및 작성 관점 | 설명용 작성 예시 (EV BMS 기준) |
| :--- | :--- | :--- | :--- |
| **CRS** | Customer Requirements Specification | 완성차 고객사가 부품사에 전달하는 최상위 요구 주문서 | *“배터리 셀 전압이 4.30V를 초과하면 고전압을 차단해야 한다.”* |
| **SyRS** | System Requirements Specification | 하드웨어(HW)+소프트웨어(SW) 통합 시스템 수준의 동작 정의 | *“BMS 시스템은 셀 전압 4.30V 초과 시 50ms 이내 고전압 컨택터를 개방해 팩을 분리한다.”* |
| **SRS** | Software Requirements Specification | MCU 펌웨어·소프트웨어 모듈 수준의 상태 천이·알고리즘 정의 | *“10ms 주기 태스크는 유효성 검증된 셀 전압이 4.30V를 초과할 경우 ERROR 상태로 천이하고 컨택터 개방을 요청한다.”* |
| **SyRTS** | System Requirements Test Specification | SyRS 충족 여부를 검증하는 HIL/실차/벤치 시험 케이스 | *“셀 모사 전압 4.29V 유지 시 정상 동작, 4.31V 인가 시 50ms 이내 컨택터 개방 확인”* |
| **SRTS** | Software Requirements Test Specification | SRS 로직·경계값·예외 처리를 검증하는 SW 단위·통합 시험 케이스 | *“경계값(4.30V/4.31V) 및 디바운스 카운터 만료 시점의 `ERROR` 상태 천이 여부 검증”* |
| **RTM** | Requirements Traceability Matrix | `CRS ↔ SyRS ↔ SRS ↔ SyRTS · SRTS` 간 양방향 연결표 | RTM을 활용하여 누락(Unmapped)·고아(Orphan) 요구사항을 점검 *(본 PoC EV BMS 88건 평가에서는 미연결·고아 항목 미발견)* |

실무에서는 위 5종 문서가 서로 분리되어 관리되는 것이 아니라, **상위 CRS의 변경(수정·신규·삭제)과 모순 검출 결과가 하위 4종 사양서 및 RTM 전체에 일관되게 전파**되어야 한다. 예를 들어 CRS 단계에서 치명(Critical) 모순이 발견된 항목은 고객사 확인(Q&A)이 끝나기 전에 확정 사양서로 굳어지지 않도록 `[보류]` 상태로 관리해야 하며, 기존 CRS에서 삭제(`DELETED`)된 조항은 연결된 기존 사내 SRS 항목에 `[폐기 검토]` 영향을 표시해야 한다.

---

## 2.2 수집한 공개 공식 표준 및 오픈소스 입력 문서 분석

실제 완성차 회사의 수주 CRS는 대외비(NDA)로 공개되지 않으므로, 본 프로젝트에서는 **출처가 명확하고 현업 자동차 전장 개발에 실제로 사용되는 공개 국제 표준 문서와 오픈소스 전기차 BMS 사양서**를 수집하여 입력 데이터셋을 구성하였다. 특히 버전 간 변경분(Diff) 검증을 위해 임의로 문서를 조작하지 않고 **공식 구버전(`v1_baseline`)과 공식 비교 대상 신버전(`v2_new`) 쌍**을 직접 확보하였으며, 2차 일반화 검증 단계에서는 개발에 사용하지 않은 **별도 AUTOSAR 모듈의 공식 PDF 3쌍(6권)**을 추가로 수집하였다.

### 2.2.1 1차 개발 및 검증용 입력 문서 4종 (EV BMS 도메인)

| 번호 | 문서명 (`v1` → `v2`) | 출처 및 공식 버전 | 포맷 | 신뢰성 및 역할 |
| :---: | :--- | :--- | :---: | :--- |
| **1** | `AUTOSAR_SRS_CAN` | AUTOSAR Classic Platform `R21-11` → `R23-11` (71p) | PDF | 차량 CAN 통신 표준 요구사양서 (`SRS_Can_*`, 파서 추출 기준 구판 122건 → 신판 131건). CAN Driver/CanIf/CanSM 계층, Bus-Off 복구, Sleep/Wake-up 정의 |
| **2** | `AUTOSAR_RS_Diagnostics` | AUTOSAR Foundation `R21-11` → `R23-11` (76p) | PDF | ISO 14229 기반 UDS 진단 및 DTC 관리 관련 AUTOSAR 요구사양서 (`RS_Diag_*`, 파서 추출 기준 구판 144건 → 신판 160건). Primary/User Fault Memory, 디바운싱, Freeze-frame, 보안 접근 정의 |
| **3** | `foxBMS 2 Core Specs` | Fraunhofer IISB 오픈소스 BMS `v1.5.0` → `master` (2026-12-01 수집) | RST | 독일 프라운호퍼 연구소 공개 고전압 BMS 사양 (`FOX-*`, 파서 추출 기준 구판 10건 → 신판 20건). 10ms 실시간 상태머신, 과전류 시 퓨즈 우선 차단(컨택터 융착 방지), HVIL 진단, 3단계 심각도 엔진 정의 |
| **4** | `RIT-EVT DEV1 BMS SRS` | Rochester Inst. of Tech. EV Team `Rev 2` *(v2 신규 합류)* | RST | IEEE SRS 템플릿 기반 전기차 BMS 펌웨어 사양 (`RIT-*`, 파서 추출 기준 신판 28건). `BMS OK` 안전 출력 신호, CANopen 통신, 충전기 핸드셰이크, 64KB Flash 메모리 제약 정의 |

*주: 위 요구사항 건수는 원문 내 ID 단순 출현 횟수(참조 포함)와 구분하여, V-SPEC 파서가 실제 요구사항 정의 블록을 추출하고 중복 ID를 제거한 결과 카드 수를 기준으로 집계하였다.*

실제 완성차 회사가 부품사에 BMS 개발용 CRS 묶음을 전달할 때도 전부가 배터리 고유 기능만 담긴 것이 아니라, **① 전 제어기 공통 표준(BSW · CAN · UDS 진단)** + **② 해당 제어기 고유 기능(BMS 상태머신 · 컨택터 · HVIL · Failsafe)** + **③ 차종별 완성차 고객 추가 사양**이 함께 내려온다. 따라서 **AUTOSAR 2권(공통 표준) + foxBMS 2·RIT-EVT 2권(BMS 고유) + 별도 OEM 추가 CRS 1권(`4_OEM_Override_CRS_v2.docx`, 16건)** 구성은 공식 원문을 바이트 단위로 보존하면서도 실제 수주 환경의 다층 문서 구조를 충실히 모사한다.

### 2.2.2 2차 외부 일반화 검증용 공식 문서 3쌍 6권 (별도 AUTOSAR 모듈)

1차 EV BMS 개발·튜닝과 소규모 합성 EV OBC(29건) 검증 이후, 기존 합성 데이터의 포맷·작성자·규모 편향을 완화하기 위한 일반화 재측정을 위해 **개발·튜닝 과정에서 사용하지 않은 별도 AUTOSAR Classic Platform 모듈 3쌍(6권)**을 AUTOSAR 공식 저장소(`autosar.org`)에서 바이트 단위 원본 그대로 추가 확보하였다.

| 모듈 | 구판 (`R21-11`, `v1`) | 신판 (`R23-11`, `v2`) | 주요 기술 영역 | 파싱 규모 (`v1` → `v2`) |
| :--- | :--- | :--- | :--- | :---: |
| **Ethernet** | `AUTOSAR_SRS_Ethernet.pdf` (365,775 B) | `AUTOSAR_CP_SRS_Ethernet.pdf` (427,218 B) | 차량 이더넷 드라이버, VLAN, PSFP 필터링·폴리싱, 시간 동기화(PTP) | 145건 → 166건 |
| **ModeManagement** | `AUTOSAR_SRS_ModeManagement.pdf` (842,199 B) | `AUTOSAR_CP_SRS_ModeManagement.pdf` (860,882 B) | ECU 상태 관리(EcuM), BswM 모드 중재, PNC(Partial Network Cluster) 종료 조정 | 138건* → 138건 |
| **WatchdogDriver** | `AUTOSAR_SRS_WatchdogDriver.pdf` (100,621 B) | `AUTOSAR_CP_SRS_WatchdogDriver.pdf` (109,392 B) | 안전 감시용 Watchdog 드라이버 모드 전환, 비활성화 금지, 타임아웃 리셋 | 10건 → 10건 |
| **합계** | **공식 PDF 3권** | **공식 PDF 3권** | **EV BMS(CAN·Diag)와 비겹침 공식 표준 세트** | **293건 → 314건** |

*\*ModeManagement 구판은 1차 파서 투입 시 제목 내 `[2]`, `[4]` 문헌 인용으로 79건만 추출되었으나, 숫자 문헌 인용을 허용하도록 정규식을 보완하여 해당 원인으로 누락된 59건을 모두 복구하였다(79건 → 138건). 제목 부재(`SRS_ModeMgm_09255`) 및 중복 ID(`SRS_ModeMgm_09270`) 등 별도의 원문 예외는 5.4절에서 설명한다. 각 파일의 원본 URL과 SHA-256 해시는 `data/holdout_external/SOURCES.md` 및 8장 참고자료에 수록하였다.*

### 2.2.3 수집 자료의 출처 신뢰성 및 적용 범위 검토

- **AUTOSAR 공식 표준 PDF (`CAN`, `Diagnostics`, `Ethernet`, `ModeManagement`, `WatchdogDriver`)**: 발행 기관(AUTOSAR 컨소시엄)과 릴리즈 버전(`R21-11`, `R23-11`)이 명확하므로 자동차 제어기 표준 요구사항 분석 및 버전 Diff 검증의 핵심 근거로 활용하였다.
- **foxBMS 2 사양서 (`v1.5.0`, `master`)**: Fraunhofer IISB의 공개 구현과 연계된 고전압 BMS 기술 사양이라는 장점이 있으나, 특정 오픈소스 아키텍처 설계에 종속될 수 있음을 고려해 참조 사양으로 구분하였다.
- **RIT-EVT DEV1 BMS SRS (`Rev 2`)**: 대학 전기차 개발팀의 IEEE SRS 작성 사례로서 양산 차량의 완성차 인증 기준을 대표하지는 않는다. 이에 각 자료의 출처 성격과 적용 범위를 구분하고, 서로 다른 계층의 사양을 결합하여 공개 자료 기반 PoC 평가 환경을 구성하였다.

---

## 2.3 15번 과제 5대 제어기 영역 통합 매핑

사전 조사한 1차 입력 문서 4종의 핵심 요구사항을 15번 과제 원문이 제시한 **자동차 제어기 5대 사양 영역(BSW · CAN · 경고등 · 진단 · Failsafe)**에 매핑하고, 이를 바탕으로 사내 기준 사양서 템플릿 **`BMS_SRS_v1.0.docx`**(v1.2, 31개 원자적 요구사항, 8열 표준 표 구조)를 구축하였다.

| 15번 과제 5대 영역 | 주요 근거 표준 / 레퍼런스 | 도출된 핵심 제어기 요구사항 항목 |
| :--- | :--- | :--- |
| **1. BSW (기반 SW)** | AUTOSAR CAN/Diag + foxBMS 2 + RIT-EVT | 실시간 주기 태스크(`1ms / 10ms / 100ms`), 모듈 계층 분리(HAL-Engine-App), Start-up/Sleep 전원 관리, 64KB Flash 메모리 및 전원 손실 내성 |
| **2. CAN 통신** | AUTOSAR SRS CAN + foxBMS CAN + RIT-EVT | 10ms 배수 주기 송신 및 위상 분산, 메일박스 포화 시 미전송 큐 재전송, 인터럽트-큐(`1ms-task`) 분리 수신, Bus-Off 감지 및 자동 복구, Heartbeat 감시 |
| **3. 경고등 (Warning)** | foxBMS Diag/BMS + RIT-EVT Safety | 3단계 심각도(`Info / Warning / Fatal`) 정책, 셀 전압·온도 사전 경고 플래그(`f_BmsState`) 송출, 치명 결함 시 `EmergencyShutoff` 긴급 알림 |
| **4. 진단 (Diagnostics)** | AUTOSAR RS Diag + foxBMS Diag + RIT-EVT | 디바운스 카운터 기반 오탐 방지, Primary/User Fault Memory(DTC·Freeze-frame), UDS 세션·보안 접근 및 응답 대기 처리(`NRC 0x78`), 컨택터 피드백 및 HVIL(10mA 임계) 진단 |
| **5. Failsafe (안전 보호)** | foxBMS BMS/Contactor + RIT-EVT Safety | `INIT-STANDBY-NORMAL-ERROR` 상태머신, 과전압·과온·HVIL 개방 시 컨택터 개방 및 `BMS OK = LOW`, **과전류 시 퓨즈 우선 용단 후 컨택터 개방(융착 방지)**, Latched 에러 복구 조건(원인 제거 + 명시적 `STANDBY` 요청) |

---

## 2.4 기존 도구·사례 비교 및 본 PoC의 차별적 위치

자동차 전장 업계의 기존 요구사항 관리 도구 및 문서 비교 방식과 본 AI PoC의 역할을 비교하여, 생성형 AI가 가장 높은 효율을 낼 수 있는 적용 지점을 도출하였다.

| 비교 항목 | 기존 사내 ALM (`IBM DOORS` / `Polarion`) | 일반 문서 Diff 도구 (`Word 비교` 등) | 본 PoC 워크벤치 (`V-SPEC`) |
| :--- | :--- | :--- | :--- |
| **주요 역할** | 확정된 요구사항의 버전·권한·추적성 공식 저장소 | 단일 문서 내 문자열 추가·삭제 하이라이트 | 수주 초기 복수 CRS(PDF·RST·DOCX)의 **사전 검토 · 모순 탐지 · 4종 초안 자동 생성** |
| **표현 변경(Paraphrasing) 구분** | 기본 요구사항 관리 업무에서는 담당자의 의미 검토 필요 | 문구·서식 차이를 표시하며 실질적 기능 변경 여부는 별도 판단 필요 | 1단계 해시 스킵 + 2단계 LLM 의미 비교로 실질 변경만 선별 |
| **한·영 문서 간 논리 모순 검출** | 제품 구성 및 확장 기능에 따라 상이 *(본 PoC에서 직접 비교 실험하지 않음)* | 문자열 비교 중심 도구에서는 의미 기반 교차 추론 미지원 | 하이브리드 RAG + LLM 교차 추론으로 모순 탐지 및 고객 Q&A 초안 생성 |
| **하위 사양서 4종 초안 생성** | 일반적인 운영 환경에서 작성자 검토 및 템플릿 기반 입력 필요 | 문서 초안 생성 기능 없음 | 사내 8열 양식 준용 Word 4종 + 7시트 Excel RTM 초안 자동 생성 + ID·수치 검증 |
| **본 프로젝트의 적용 전략** | **대체 대상이 아님** (본과제 시 API 연동 대상) | 사전 전처리 수준에 그침 | **ALM 등록 전 단계(수주 초기 검토·초안 작성)를 가속하고, 사람이 화면에서 직접 검수·수정하도록 지원** |

이 사전 자료조사를 통해 ① 실제 현업에서 쓰이는 공식 다중 포맷 문서(PDF·RST·DOCX)를 그대로 다뤄야 한다는 점, ② ALM을 대체하려는 과도한 범위 대신 **수주 초기 검토·모순 검출·초안 작성·사람 검수**에 집중해야 한다는 점, ③ AI의 ID 참조 오류와 수치 누락을 탐지·완화하기 위해 **결정론적 파이썬 검증기**를 결합해야 한다는 핵심 설계 원칙을 확립하였다.
