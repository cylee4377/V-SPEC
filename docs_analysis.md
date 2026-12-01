# 공개 BMS 및 자동차 제어기 표준 문서 3종 분석 보고서

본 문서는 `input/` 폴더에 수집된 3종의 공개 표준·오픈소스 문서를 분석하고, **15번 과제(고객요구사양서 기반 사양서 자동 검토·작성)**의 BMS 제어기 도메인 기준 사양서(SRS/CRS) 작성을 위해 핵심 요구사항을 체계적으로 정리한 분석 문서입니다.

---

## 1. 수집 문서 현황 (`input/` 폴더)

| 번호 | 파일명 | 출처 및 버전 | 문서 성격 | 주요 포함 내용 |
| :---: | :--- | :--- | :--- | :--- |
| **1-A** | `1_AUTOSAR_SRS_CAN.pdf` | AUTOSAR Classic Platform R23-11 (71p) | 자동차 CAN 통신 표준 요구사양서 | CAN Driver/Interface/State Manager, Bus-Off 복구, Wake-up/Sleep, PDU 송수신, 에러 처리 (고유 요구사항 297건) |
| **1-B** | `1_AUTOSAR_RS_Diagnostics.pdf` | AUTOSAR Foundation R23-11 (76p) | 자동차 진단(UDS/DTC) 표준 요구사양서 | ISO 14229(UDS) 세션·보안접근, Primary/User Fault Memory, DTC 설정·조합·디바운싱, 응답 억제, 부트로더 연동 (고유 요구사항 434건) |
| **2** | `2_foxBMS2_Core_Specs.rst` | Fraunhofer IISB foxBMS 2 (GitHub `master`) | 산업/자동차용 오픈소스 BMS 모듈 사양서 | BMS 상태머신(STANDBY/NORMAL/ERROR), 과전류 시 퓨즈 우선 차단(컨택터 융착 방지), CAN 주기/비동기 큐 송수신, 진단 엔진(Info/Warning/Fatal + Debounce + Delay), Contactor 피드백 검증, Interlock 회로·소프트웨어 진단 |
| **3** | `3_RIT_EVT_BMS_SRS.rst` | RIT Electric Vehicle Team DEV1 BMS (Rev 2) | IEEE 템플릿 기반 EV BMS 공식 SRS | STM32F334r8 + TI BQ76952 기반 BMS 펌웨어 SRS, BMS OK 안전 신호 제어, CANopen 통신, 열/전압/커넥터 인터록 감시, 충전기 핸드셰이크, 64KB Flash 메모리 제약 |

---

## 2. 문서별 핵심 분석

### 2.1 AUTOSAR 공식 표준 (`1_AUTOSAR_SRS_CAN.pdf`, `1_AUTOSAR_RS_Diagnostics.pdf`)
자동차 제어기(ECU)의 **BSW(Basic Software) · CAN · 진단(Diagnostics)** 영역에 대한 국제 업계 표준 요구사항을 정의합니다.

* **CAN 통신 (`SRS_Can_*`):**
  * 모듈화 아키텍처(`RS_BRF_01000`, `RS_BRF_01056`): CAN Driver, CanIf, CanSM 등 계층 분리.
  * 전원·모드 관리(`RS_BRF_01096`, `RS_BRF_01104`): 제어기 Start-up/Shut-down 및 Sleep/Wake-up 지원.
  * 통신 이상 대응: CAN Bus-Off 감지 및 자동 복구 시퀀스, 송수신 버퍼 관리 및 에러 통지.
* **진단 및 고장 관리 (`RS_Diag_*`):**
  * 고장 메모리(`RS_Diag_04150`, `RS_Diag_04214`): ISO 표준 기반 Primary Fault Memory 및 사용자 정의 고장 메모리 지원.
  * 이벤트 관리(`RS_Diag_04200`, `RS_Diag_04115`): 이벤트 조합(Event Combination), DTC 설정 제어(`DTCSettingControlOptionRecord`), 디바운싱(Debouncing) 및 Freeze-frame 데이터 저장.
  * UDS 서비스 및 보안(`RS_Diag_04006`, `RS_Diag_04005`, `RS_Diag_04016`, `RS_Diag_04098`): 진단 세션 관리, Security Access 레벨 제어, Busy(NRC 0x78) 처리, 부트로더 연동.

---

### 2.2 foxBMS 2 공식 사양서 (`2_foxBMS2_Core_Specs.rst`)
실제 고전압 전기차용 BMS 소프트웨어의 **상태 머신, 컨택터 제어, 진단 엔진, 인터록 안전 로직**을 구체적으로 정의합니다.

* **BMS 상태 머신 및 안전 로직 (`bms.rst`):**
  * **실시간 태스크:** `10ms-task`에서 유효성 검증(`Plausibility`)된 측정값을 기반으로 `BMS_Trigger()`를 실행해 반응 지연 최소화.
  * **상태 전이:** `INIT → STANDBY(모든 컨택터 개방) ↔ NORMAL(컨택터 폐쇄, 전류 허용) → ERROR(치명 결함 시 자동 진입, 컨택터 개방)`.
  * **ERROR 복구 조건:** 결함 원인이 완전히 제거되고, 상위 제어기(VCU)로부터 명시적인 `STANDBY` 요청을 수신해야만 복귀 가능.
  * **과전류 시 컨택터 융착 방지(핵심 Failsafe):** 컨택터 최대 차단 전류를 초과하는 과전류 발생 시 컨택터를 즉시 열면 접점이 영구 융착(Welding)되므로, **배터리 퓨즈가 먼저 용단되어 전류가 차단될 때까지 대기한 후 컨택터를 개방**.
* **CAN 통신 모듈 (`can.rst`):**
  * **주기 송신:** `10ms-task`에서 `CAN_PeriodicTransmit()` 호출(전송 주기는 10ms 배수, 위상 오프셋 지원으로 버스 부하 분산), 메일박스 포화 시 미전송 큐(`ftsk_canTxUnsentMessagesQueue`)에 저장 후 재전송.
  * **수신 처리:** 인터럽트(`CAN_RxInterrupt`)에서는 DB 직접 접근을 금지하고 `ftsk_canRxQueue`에 적재, `1ms-task`의 `CAN_ReadRxBuffer()`에서 콜백 처리.
  * **긴급 알림:** 치명 결함 감지 시 CAN 메시지 `f_BmsState`의 `EmergencyShutoff` 플래그를 즉시 설정해 상위 제어기에 통지.
* **진단 엔진 (`diag.rst`):**
  * **디바운스 카운터:** 순간 노이즈·전류 피크로 인한 오탐 방지를 위해 모든 진단 항목에 설정 가능한 디바운스 카운터 적용.
  * **3단계 심각도(Severity):** `Info` / `Warning`(CAN 통지만 수행, 직접 차단 없음) vs `Fatal Error`(설정된 **Delay Time** 경과 후 `ERROR` 상태 전환 및 컨택터 개방).
* **컨택터 및 인터록 (`contactor.rst`, `interlock.rst`):**
  * **컨택터 피드백 검증:** Plus/Minus/Precharge 컨택터별 명령 상태와 실제 피드백(전류 기반 또는 NO/NC 디지털 핀) 일치 여부를 상시 감시(`CONT_CheckFeedback()`), 불일치 시 진단 이벤트 발생.
  * **고전압 인터록(HVIL):** 5V 정전원 기반 10mA 임계값 비교기(로우사이드 전류 센싱 0~100mA → 0~4V 스케일링, 최대 50mA 제한) 및 하이/로우사이드 전압 분압(5.6kΩ / 3.9kΩ)으로 커넥터 탈거·단선 감지 시 즉시 진단 오류 보고.

---

### 2.3 RIT-EVT DEV1 BMS 공식 SRS (`3_RIT_EVT_BMS_SRS.rst`)
**IEEE SRS 표준 템플릿**을 충실히 따른 전기차용 BMS 펌웨어 요구사양서로, 문서 목차 구성과 비기능 요구사항 작성에 훌륭한 레퍼런스를 제공합니다.

* **문서 구조(IEEE 표준):** Introduction(Purpose, Scope) → Overall Description(Interfaces, Memory Constraints, Operations, Product Functions) → Specific Requirements(External Interface Formats) → Nonfunctional Requirements → Appendix(Glossary, References, Revision).
* **핵심 안전 신호(`BMS OK`):**
  * 평상시/보관 시 `LOW`, 차량/충전기 장착 및 정상 상태 확인 시 `HIGH` 출력.
  * 활성화 사전 조건 2가지: ① 고전압 커넥터 인터록(HVIL) 정상 감지, ② PVC(차량제어기) 또는 충전 제어기의 CANopen Heartbeat 수신.
  * 이상 감지 항목: AFE(BQ76952) I2C 통신 실패, AFE 알람, 팩/PCB 과온, 셀 과전압/저전압 → 즉시 `BMS OK = LOW` 전환 및 에러 상태 진입(복구 시 특정 CAN 리셋 시퀀스 필요).
* **충전 핸드셰이크:** 충전 시작 전 인터록 + 충전기 Heartbeat + 배터리 건전성 확인 후 `BMS OK = HIGH` 인가, 충전 중에도 실시간 진단 데이터 지속 송신 및 이상 시 즉시 차단.
* **외부 인터페이스 및 제약:**
  * 확장 CAN ID(`0x800` Read/Write 요청, `0x801` 응답) 기반 AFE 레지스터 브릿지 인터페이스 정의.
  * 비기능 제약: C/C++ 개발, 64KB Flash 메모리 이내 동작, 전원 손실(Power Loss) 내성, 고장 케이스 테스트 필수.

---

## 3. 15번 과제 5대 분야(BSW·CAN·경고등·진단·Failsafe) 통합 매핑

3개 문서의 강점을 결합하여, 현대차그룹 15번 과제 원문의 **5대 제어기 사양 영역**에 다음과 같이 매핑합니다.

| 15번 과제 영역 | 반영 표준 / 레퍼런스 | BMS SRS 핵심 요구사항 도출 항목 |
| :--- | :--- | :--- |
| **1. BSW (기반 SW)** | AUTOSAR CAN/Diag + foxBMS + RIT-EVT | 실시간 주기 태스크(`1ms / 10ms / 100ms`), 모듈 계층 분리(HAL-Engine-App), Start-up/Sleep 전원 관리, 메모리·전원 손실 내성 |
| **2. CAN 통신** | AUTOSAR SRS CAN + foxBMS CAN + RIT-EVT | 주기 송신(10ms 배수, 위상 분산) 및 미전송 큐 재전송, 인터럽트-큐 기반 1ms 수신 처리, Heartbeat/타임아웃 감시, Bus-Off 복구 |
| **3. 경고등 (Warning)** | foxBMS Diag/BMS + RIT-EVT Safety | 3단계 심각도(`Info / Warning / Fatal`) 구분, 과온·셀 전압 이상 시 사전 경고 플래그 CAN 송신(`f_BmsState`), `EmergencyShutoff` 긴급 알림 |
| **4. 진단 (Diagnostics)** | AUTOSAR RS Diag + foxBMS Diag + RIT-EVT | 디바운싱 카운터 기반 오탐 방지, Primary Fault Memory(DTC 저장·Freeze-frame), UDS 세션·보안접근, 컨택터 피드백 불일치 및 HVIL(10mA 임계) 진단 |
| **5. Failsafe (안전 보호)** | foxBMS BMS/Contactor + RIT-EVT OK Signal | `INIT-STANDBY-NORMAL-ERROR` 상태머신, 과전압·과온·인터록 개방 시 컨택터 개방 및 `BMS OK = LOW`, **과전류 시 퓨즈 우선 용단 후 컨택터 개방(융착 방지)**, Latched 에러 복구 조건(원인 제거 + 명시적 리셋/STANDBY 요청) |
