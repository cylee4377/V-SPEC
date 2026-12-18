"""
2-2단계: 조정에 쓰지 않은 미사용(Unseen Hold-out) 고객 CRS 세트 구축 스크립트
도메인: 전기차 11kW 양방향 온보드차저 (EV On-Board Charger, OBC)

구성:
- data/holdout_unseen/v1_baseline/: 2개 문서, 총 18건 (영문 표준 10건 + 한글 OEM 8건)
- data/holdout_unseen/v2_new/: 3개 문서, 총 28건 (영문 표준 9건 + 영문 기능안전 7건 + 한글 OEM 12건)
- eval/holdout_ground_truth.json:
  * 정합성 모순(Positive) 10건 (한·영 교차 9건 + 영·영 교차 1건)
  * 비충돌 유사 쌍(Hard Negative) 10건
  * 변경분(Diff) 전수 라벨 30건 (UNCHANGED 10 [해시동일 7 + 표현변형 3] / MODIFIED 6 / ADDED 12 / DELETED 2)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

import docx

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.parser import parse_directory

OUT_V1 = BASE / "data" / "holdout_unseen" / "v1_baseline"
OUT_V2 = BASE / "data" / "holdout_unseen" / "v2_new"
GT_PATH = BASE / "eval" / "holdout_ground_truth.json"


def _write_crs_docx(path: Path, doc_title: str, sections: List[Dict], is_korean: bool = False) -> None:
    """parser.py의 parse_docx() 표준 포맷에 맞춰 Word CRS 문서를 생성합니다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = docx.Document()
    doc.add_heading(doc_title, level=0)

    headers = (
        ["CRS ID", "항목", "요구사항 내용", "파라미터/조건", "ASIL", "검증 방법"]
        if is_korean
        else ["CRS ID", "Title", "Description", "Parameters", "ASIL", "Verification"]
    )

    for sec in sections:
        doc.add_heading(sec["heading"], level=1)
        tbl = doc.add_table(rows=1, cols=6)
        for i, h in enumerate(headers):
            tbl.rows[0].cells[i].text = h
        for row in sec["rows"]:
            cells = tbl.add_row().cells
            cells[0].text = row["req_id"]
            cells[1].text = row["title"]
            cells[2].text = row["description"]
            cells[3].text = row["parameters"]
            cells[4].text = row["asil"]
            cells[5].text = row["verification"]

    doc.save(str(path))


def build_dataset() -> None:
    # ------------------------------------------------------------------
    # 1. v1_baseline (기존 양산 기준, 2개 문서, 총 18건)
    # ------------------------------------------------------------------
    v1_std_sections = [
        {
            "heading": "1. AC Input and Control Pilot Standard (IEC 61851-1)",
            "rows": [
                {
                    "req_id": "OBC-STD-001",
                    "title": "AC Input Voltage Operating Range",
                    "description": "The On-Board Charger (OBC) shall operate normally within single-phase or three-phase AC input voltage range of 180V to 264V AC at 50Hz or 60Hz line frequency.",
                    "parameters": "180V, 264V, 50Hz, 60Hz",
                    "asil": "QM",
                    "verification": "Bench Test",
                },
                {
                    "req_id": "OBC-STD-002",
                    "title": "Control Pilot (CP) 1kHz PWM Current Regulation",
                    "description": "The OBC shall decode the 1kHz Control Pilot (CP) PWM signal duty cycle between 10% and 96% to determine the maximum allowable AC supply current per IEC 61851-1.",
                    "parameters": "1kHz, 10%, 96%",
                    "asil": "ASIL-B",
                    "verification": "HIL Test",
                },
                {
                    "req_id": "OBC-STD-003",
                    "title": "Proximity Pilot (PP) Cable Ampacity Detection",
                    "description": "The OBC shall measure the Proximity Pilot (PP) coding resistance to identify cable ampacity: 150Ω for 63A, 220Ω for 32A, and 680Ω for 20A.",
                    "parameters": "150Ω, 63A, 220Ω, 32A, 680Ω, 20A",
                    "asil": "ASIL-A",
                    "verification": "Bench Test",
                },
                {
                    "req_id": "OBC-STD-004",
                    "title": "PFC Power Factor and Total Harmonic Distortion",
                    "description": "At rated load condition, the Power Factor Correction (PFC) stage shall achieve a power factor of at least 0.98 and Total Harmonic Distortion (THD) of 5% or lower.",
                    "parameters": "5%",
                    "asil": "QM",
                    "verification": "Power Analyzer Test",
                },
                {
                    "req_id": "OBC-STD-005",
                    "title": "AC-to-DC Rated Conversion Efficiency",
                    "description": "The OBC shall maintain AC-to-DC power conversion efficiency of at least 94.0% at 11kW rated output under nominal 400V DC bus voltage.",
                    "parameters": "94.0%, 400V",
                    "asil": "QM",
                    "verification": "Chamber Test",
                },
                {
                    "req_id": "OBC-STD-006",
                    "title": "Isolated DC Output Voltage Range",
                    "description": "The isolated DC-DC converter stage shall regulate DC output voltage across 250V to 450V DC to support 400V battery platforms.",
                    "parameters": "250V, 450V, 400V",
                    "asil": "ASIL-B",
                    "verification": "Bench Test",
                },
                {
                    "req_id": "OBC-STD-007",
                    "title": "Residual Current Detection (RCD) Trip",
                    "description": "When AC leakage current exceeds 30mA or DC leakage current exceeds 6mA, the OBC internal RCD monitor shall open the AC input relay within 40ms.",
                    "parameters": "30mA, 6mA, 40ms",
                    "asil": "ASIL-C",
                    "verification": "Safety Test",
                },
                {
                    "req_id": "OBC-STD-008",
                    "title": "Charge Inlet Connector Lock Pre-Check",
                    "description": "Before transitioning to IEC 61851 State C power transfer, the OBC shall actuate and verify charge inlet connector lock engagement within 300ms; entry into State C is prohibited if unlocked.",
                    "parameters": "300ms",
                    "asil": "ASIL-B",
                    "verification": "HIL Test",
                },
                {
                    "req_id": "OBC-STD-009",
                    "title": "CAN Charging Status Frame Periodicity",
                    "description": "The OBC shall transmit the charging status CAN frame 0x321 at a fixed cyclic period of 100ms; transmitting faster than 50ms is prohibited to preserve powertrain bus load.",
                    "parameters": "0x321, 100ms, 50ms",
                    "asil": "QM",
                    "verification": "CANoe Test",
                },
                {
                    "req_id": "OBC-STD-010",
                    "title": "Legacy 3.3kW Single-Phase Fallback",
                    "description": "For legacy Gen-1 vehicle harnesses, the OBC shall support a dedicated 3.3kW single-phase mode capped at 16A AC input.",
                    "parameters": "16A",
                    "asil": "QM",
                    "verification": "Bench Test",
                },
            ],
        }
    ]

    v1_oem_sections = [
        {
            "heading": "1. 고객사 양산 OBC 제어 및 보호 요구사항",
            "rows": [
                {
                    "req_id": "OBC-OEM-001",
                    "title": "충전 인렛 커넥터 잠금 상태 감시",
                    "description": "OBC는 충전 시작 전 커넥터 잠금 액추에이터의 피드백 스위치 상태를 10ms 주기로 감시하여 잠금 완료 신호를 VCU에 보고해야 한다.",
                    "parameters": "10ms",
                    "asil": "ASIL-B",
                    "verification": "HIL 시험",
                },
                {
                    "req_id": "OBC-OEM-002",
                    "title": "냉각수 온도 기반 출력 디레이팅",
                    "description": "OBC는 냉각수 유입 온도가 65℃를 초과할 경우 충전 출력 전류를 선형적으로 감쇄하여 75℃에서 정격의 50% 이하로 제한해야 한다.",
                    "parameters": "65℃, 75℃, 50%",
                    "asil": "ASIL-A",
                    "verification": "환경 챔버 시험",
                },
                {
                    "req_id": "OBC-OEM-003",
                    "title": "AC 입력 과전압 보호 차단",
                    "description": "AC 입력 전압이 275V를 초과하는 과전압 상태가 감지되면 OBC는 50ms 이내에 AC 입력 릴레이를 개방하여 내부 회로를 보호해야 한다.",
                    "parameters": "275V, 50ms",
                    "asil": "ASIL-B",
                    "verification": "벤치 시험",
                },
                {
                    "req_id": "OBC-OEM-004",
                    "title": "충전 종료 후 DC 링크 커패시터 방전",
                    "description": "충전 종료 명령 수신 후 OBC는 DC 링크 커패시터 전압을 60V 이하로 방전해야 하며, 서지 전류 억제를 위해 방전 시간은 최소 2500ms 이상 완만하게 유지해야 한다.",
                    "parameters": "60V, 2500ms",
                    "asil": "ASIL-B",
                    "verification": "벤치 시험",
                },
                {
                    "req_id": "OBC-OEM-005",
                    "title": "OBC 고장 경고등 CAN 신호 송출",
                    "description": "OBC 내부 중대 고장이 확정되면 200ms 이내에 클러스터 경고등 점등 요청 신호를 CAN ID 0x322로 송출해야 한다.",
                    "parameters": "200ms, 0x322",
                    "asil": "ASIL-B",
                    "verification": "CANoe 시험",
                },
                {
                    "req_id": "OBC-OEM-006",
                    "title": "UDS 진단 세션 및 DTC 저장",
                    "description": "OBC는 ISO 14229 UDS 기반 확장 진단 세션($10 03) 진입 및 고장 코드(DTC) 읽기($19)·삭제($14) 서비스를 지원해야 한다.",
                    "parameters": "$10, $19, $14",
                    "asil": "QM",
                    "verification": "진단기 시험",
                },
                {
                    "req_id": "OBC-OEM-007",
                    "title": "극저온 초기 기동 소프트 스타트",
                    "description": "냉각수 온도가 -20℃ 이하인 극저온 환경에서 충전 개시 시, OBC는 5s 동안 출력 전류를 선형 증가시키는 소프트 스타트를 수행해야 한다.",
                    "parameters": "-20℃, 5s",
                    "asil": "QM",
                    "verification": "저온 챔버 시험",
                },
                {
                    "req_id": "OBC-OEM-008",
                    "title": "1세대 저속 충전 LED 점멸 패턴",
                    "description": "1세대 차량 충전구 상태 LED는 충전 대기 시 1Hz 녹색 점멸, 충전 완료 시 상시 점등을 표시해야 한다.",
                    "parameters": "1Hz",
                    "asil": "QM",
                    "verification": "실차 시험",
                },
            ],
        }
    ]

    # ------------------------------------------------------------------
    # 2. v2_new (신규 수주 고객 문서, 3개 문서, 총 28건)
    # ------------------------------------------------------------------
    v2_std_sections = [
        {
            "heading": "1. AC Input and Control Pilot Standard (IEC 61851-1 Rev.2)",
            "rows": [
                # UNCHANGED (exact hash)
                v1_std_sections[0]["rows"][0],
                # MODIFIED (adds 1500ms ramp-down rule -> conflicts with OBC-SAF-004 100ms cutoff)
                {
                    "req_id": "OBC-STD-002",
                    "title": "Control Pilot (CP) 1kHz PWM Current Regulation and Ramp-Down",
                    "description": "The OBC shall decode the 1kHz Control Pilot (CP) PWM duty cycle between 10% and 96% per IEC 61851-1. Upon a CP State C to State B transition, the OBC must maintain a gradual AC current ramp-down taking at least 1500ms to avoid grid voltage flicker.",
                    "parameters": "1kHz, 10%, 96%, 1500ms",
                    "asil": "ASIL-B",
                    "verification": "HIL Test",
                },
                # UNCHANGED (wording/format change only — same numerical & functional meaning)
                {
                    "req_id": "OBC-STD-003",
                    "title": "Proximity Pilot (PP) Cable Current Capacity Detection",
                    "description": "To determine charging cable current rating, the OBC shall sense the Proximity Pilot (PP) resistor value as follows: 150Ω corresponds to 63A, 220Ω corresponds to 32A, and 680Ω corresponds to 20A.",
                    "parameters": "150Ω, 63A, 220Ω, 32A, 680Ω, 20A",
                    "asil": "ASIL-A",
                    "verification": "Bench Test",
                },
                # UNCHANGED (exact hash)
                v1_std_sections[0]["rows"][3],
                # MODIFIED (efficiency 95.5% + continuous 100% rated power up to 70C without derating -> conflicts with OBC-OEM-002)
                {
                    "req_id": "OBC-STD-005",
                    "title": "AC-to-DC Rated Efficiency and Full-Power Thermal Envelope",
                    "description": "The OBC shall achieve at least 95.5% conversion efficiency at 11kW rated output and shall continuously sustain 100% rated 11kW power without any current derating up to 70℃ coolant inlet temperature.",
                    "parameters": "95.5%, 100%, 70℃",
                    "asil": "QM",
                    "verification": "Chamber Test",
                },
                # MODIFIED (expanded to 850V DC)
                {
                    "req_id": "OBC-STD-006",
                    "title": "Wide-Range Isolated DC Output Voltage",
                    "description": "The isolated DC-DC converter stage shall regulate DC output voltage across a wide range of 250V to 850V DC to support both 400V and 800V EV battery platforms.",
                    "parameters": "250V, 850V, 400V, 800V",
                    "asil": "ASIL-B",
                    "verification": "Bench Test",
                },
                # UNCHANGED (wording change only — same 30mA AC / 6mA DC / 40ms)
                {
                    "req_id": "OBC-STD-007",
                    "title": "Residual Current Detection (RCD) Leakage Trip",
                    "description": "If AC residual leakage exceeds 30mA or DC residual leakage exceeds 6mA, the integrated RCD protection shall disconnect the AC input relay within 40ms.",
                    "parameters": "30mA, 6mA, 40ms",
                    "asil": "ASIL-C",
                    "verification": "Safety Test",
                },
                # UNCHANGED (exact hash)
                v1_std_sections[0]["rows"][7],
                # UNCHANGED (exact hash)
                v1_std_sections[0]["rows"][8],
                # OBC-STD-010 DELETED
            ],
        }
    ]

    v2_safety_sections = [
        {
            "heading": "2. Functional Safety and Cybersecurity Requirements (ISO 26262 / UNECE R155)",
            "rows": [
                {
                    "req_id": "OBC-SAF-001",
                    "title": "Galvanic Isolation Resistance Monitoring",
                    "description": "The OBC shall monitor HV-to-chassis galvanic isolation resistance and latch an isolation fault within 200ms if resistance drops below 500Ω/V.",
                    "parameters": "200ms, 500Ω",
                    "asil": "ASIL-C",
                    "verification": "Safety Test",
                },
                {
                    "req_id": "OBC-SAF-002",
                    "title": "DC Link Active Discharge Safety Limit",
                    "description": "Upon charging shutdown or HV interlock open, the OBC active discharge circuit shall reduce the DC link bus voltage to 60V or lower within 1000ms (1s) maximum to prevent electric shock.",
                    "parameters": "60V, 1000ms, 1s",
                    "asil": "ASIL-C",
                    "verification": "Safety Test",
                },
                {
                    "req_id": "OBC-SAF-003",
                    "title": "SiC MOSFET Junction Over-Temperature Permanent Latch",
                    "description": "If SiC MOSFET junction temperature reaches 150℃, the OBC shall immediately disable all gate PWM outputs and permanently latch the fault state until a full ignition power cycle (IG OFF to ON); automatic restart without ignition cycle is strictly prohibited.",
                    "parameters": "150℃",
                    "asil": "ASIL-C",
                    "verification": "Fault Injection Test",
                },
                {
                    "req_id": "OBC-SAF-004",
                    "title": "CP State C to State B Immediate Current Cutoff",
                    "description": "When the Control Pilot (CP) signal transitions from State C to State B, the OBC shall terminate AC input current to 0A within 100ms maximum to ensure safe unplugging.",
                    "parameters": "0A, 100ms",
                    "asil": "ASIL-B",
                    "verification": "HIL Test",
                },
                {
                    "req_id": "OBC-SAF-005",
                    "title": "Charge Connector Unlock Safety Interlock",
                    "description": "The OBC shall strictly prohibit unlocking the charge inlet connector whenever DC output current exceeds 1A or DC bus voltage exceeds 60V, regardless of user switch input, to prevent high-voltage arcing.",
                    "parameters": "1A, 60V",
                    "asil": "ASIL-C",
                    "verification": "Safety Test",
                },
                {
                    "req_id": "OBC-SAF-006",
                    "title": "UDS Security Access ($27) Mandatory for EEPROM Calibration",
                    "description": "All EEPROM calibration parameter write operations shall strictly require successful UDS Security Access ($27) Seed/Key Level 0x03 authentication without exception, including manufacturing end-of-line modes.",
                    "parameters": "$27, 0x03",
                    "asil": "QM",
                    "verification": "Cybersecurity Test",
                },
                {
                    "req_id": "OBC-SAF-007",
                    "title": "VCU CAN Command Timeout Failsafe",
                    "description": "If the VCU charging command CAN frame 0x210 is not received for 500ms, the OBC shall immediately transition to Safe-Stop state and open the AC input relay.",
                    "parameters": "0x210, 500ms",
                    "asil": "ASIL-B",
                    "verification": "HIL Test",
                },
            ],
        }
    ]

    v2_oem_sections = [
        {
            "heading": "3. 고객사 신규 수주 OBC 요구사양 (Rev.2)",
            "rows": [
                # MODIFIED (allows State C 3.3kW charging even when connector unlocked -> conflicts with OBC-STD-008)
                {
                    "req_id": "OBC-OEM-001",
                    "title": "충전 인렛 커넥터 잠금 감시 및 비상 미잠금 충전 허용",
                    "description": "OBC는 커넥터 잠금 액추에이터 상태를 10ms 주기로 감시하되, 액추에이터 고장으로 잠금이 실패한 경우에도 고객 편의성을 위해 미잠금 상태에서 IEC 61851 State C(3.3kW 저속 충전) 진입을 허용해야 한다.",
                    "parameters": "10ms",
                    "asil": "ASIL-B",
                    "verification": "HIL 시험",
                },
                # MODIFIED (65C->60C derating -> conflicts with OBC-STD-005 no derating up to 70C)
                {
                    "req_id": "OBC-OEM-002",
                    "title": "냉각수 온도 기반 출력 디레이팅 강화",
                    "description": "OBC는 냉각수 유입 온도가 60℃를 초과하면 즉시 충전 출력 전류를 선형 감쇄하여 70℃ 시점에서 정격 출력의 50% 이하로 반드시 제한해야 한다.",
                    "parameters": "60℃, 70℃, 50%",
                    "asil": "ASIL-A",
                    "verification": "환경 챔버 시험",
                },
                # UNCHANGED (wording change only — same 275V / 50ms)
                {
                    "req_id": "OBC-OEM-003",
                    "title": "AC 입력 과전압 감지 시 릴레이 보호 개방",
                    "description": "OBC는 입력 교류 전압이 275V를 초과할 경우 내부 소자 손상을 막기 위해 50ms 이내로 AC 입력 릴레이를 차단해야 한다.",
                    "parameters": "275V, 50ms",
                    "asil": "ASIL-B",
                    "verification": "벤치 시험",
                },
                # UNCHANGED (exact hash — conflicts with newly added OBC-SAF-002 1000ms limit!)
                v1_oem_sections[0]["rows"][3],
                # UNCHANGED (exact hash)
                v1_oem_sections[0]["rows"][4],
                # UNCHANGED (exact hash)
                v1_oem_sections[0]["rows"][5],
                # MODIFIED (5s -> 3s ramp-up)
                {
                    "req_id": "OBC-OEM-007",
                    "title": "극저온 초기 기동 소프트 스타트 단축",
                    "description": "냉각수 온도가 -20℃ 이하인 극저온 환경에서 충전 개시 시, OBC는 초기 대기 시간 단축을 위해 3s 동안 출력 전류를 선형 증가시키는 소프트 스타트를 수행해야 한다.",
                    "parameters": "-20℃, 3s",
                    "asil": "QM",
                    "verification": "저온 챔버 시험",
                },
                # OBC-OEM-008 DELETED
                # ADDED (conflicts with OBC-STD-009 100ms / no <50ms)
                {
                    "req_id": "OBC-OEM-009",
                    "title": "CAN 충전 상태 프레임 20ms 고속 송신",
                    "description": "OBC는 충전 제어 응답성 향상을 위해 충전 상태 CAN 프레임 0x321을 반드시 20ms 고정 주기로 연속 송신해야 한다.",
                    "parameters": "0x321, 20ms",
                    "asil": "QM",
                    "verification": "CANoe 시험",
                },
                # ADDED (conflicts with OBC-SAF-005 unlock inhibit >1A or >60V)
                {
                    "req_id": "OBC-OEM-010",
                    "title": "비상 해제 버튼 입력 시 즉시 커넥터 잠금 해제",
                    "description": "충전 진행 중 운전자가 차량 내 비상 해제 버튼을 누르면, OBC는 현재 출력 전류나 DC 버스 전압의 차단 완료를 기다리지 않고 즉시 충전 인렛 커넥터 잠금을 해제해야 한다.",
                    "parameters": "0ms",
                    "asil": "ASIL-B",
                    "verification": "실차 시험",
                },
                # ADDED (conflicts with OBC-SAF-003 permanent latch until ignition cycle)
                {
                    "req_id": "OBC-OEM-011",
                    "title": "SiC 파워모듈 과온 보호 후 무인 자동 재충전",
                    "description": "SiC MOSFET 접합부 온도가 150℃에 도달해 출력이 차단된 경우, 온도가 120℃ 이하로 냉각되고 10s가 경과하면 이그니션 사이클 없이 자동으로 충전을 재개해야 한다.",
                    "parameters": "150℃, 120℃, 10s",
                    "asil": "ASIL-B",
                    "verification": "챔버 시험",
                },
                # ADDED (conflicts with OBC-SAF-006 mandatory $27 without exception)
                {
                    "req_id": "OBC-OEM-012",
                    "title": "양산 공장 라인 캘리브레이션 보안 인증 생략",
                    "description": "양산 공장 EOL(End-of-Line) 검사 공정에서 작업 시간 단축을 위해 EEPROM 캘리브레이션 파라미터 기록 시 UDS 보안 인증($27) 절차를 생략하고 즉시 쓰기를 허용해야 한다.",
                    "parameters": "$27",
                    "asil": "QM",
                    "verification": "진단기 시험",
                },
                # ADDED (conflicts with OBC-STD-007 40ms RCD trip)
                {
                    "req_id": "OBC-OEM-013",
                    "title": "누설전류(RCD) 감지 시 오동작 방지 500ms 지연 차단",
                    "description": "AC 30mA 또는 DC 6mA 누설전류가 감지되더라도 순간 노이즈에 의한 오차단을 방지하기 위해 OBC는 최소 500ms 디바운스 지연 시간을 유지한 뒤 AC 입력 릴레이를 개방해야 한다.",
                    "parameters": "30mA, 6mA, 500ms",
                    "asil": "ASIL-C",
                    "verification": "안전 시험",
                },
                # ADDED (conflicts with OBC-SAF-007 500ms Safe-Stop & open AC relay)
                {
                    "req_id": "OBC-OEM-014",
                    "title": "VCU CAN 제어 프레임 미수신 시 3초간 충전 유지",
                    "description": "VCU 충전 제어 프레임 0x210이 수신되지 않더라도 통신 순간 단절 복구를 위해 OBC는 즉시 릴레이를 개방하지 않고 직전 목표 전류로 최소 3000ms 동안 충전을 계속 유지해야 한다.",
                    "parameters": "0x210, 3000ms",
                    "asil": "ASIL-B",
                    "verification": "HIL 시험",
                },
            ],
        }
    ]

    _write_crs_docx(OUT_V1 / "1_OBC_IEC61851_Std_v1.docx", "EV OBC Standard CRS v1.0", v1_std_sections, is_korean=False)
    _write_crs_docx(OUT_V1 / "2_OBC_OEM_KR_v1.docx", "EV OBC 고객사 양산 요구사양서 v1.0", v1_oem_sections, is_korean=True)

    _write_crs_docx(OUT_V2 / "1_OBC_IEC61851_Std_v2.docx", "EV OBC Standard CRS v2.0", v2_std_sections, is_korean=False)
    _write_crs_docx(OUT_V2 / "2_OBC_Safety_EN_v2.docx", "EV OBC Functional Safety & Security CRS v2.0", v2_safety_sections, is_korean=False)
    _write_crs_docx(OUT_V2 / "3_OBC_OEM_KR_v2.docx", "EV OBC 고객사 신규 수주 요구사양서 v2.0", v2_oem_sections, is_korean=True)

    # ------------------------------------------------------------------
    # 3. 정답지 (eval/holdout_ground_truth.json) 구축
    # ------------------------------------------------------------------
    conflicts = [
        {
            "id": "CONF-H01",
            "pair": ["OBC-OEM-004", "OBC-SAF-002"],
            "severity": "Critical",
            "conflict_type": "방전 시간 물리적 충돌 (최소 2500ms vs 최대 1000ms)",
            "summary": "OEM은 DC 링크 60V 이하 방전을 최소 2500ms 이상 완만하게 유지하라고 요구하나, 기능안전 사양은 감전 방지를 위해 최대 1000ms 이내 완료를 의무화함.",
        },
        {
            "id": "CONF-H02",
            "pair": ["OBC-STD-009", "OBC-OEM-009"],
            "severity": "Major",
            "conflict_type": "CAN 프레임 송신 주기 충돌 (100ms·50ms 미만 금지 vs 20ms 고정)",
            "summary": "표준은 CAN 0x321을 100ms 고정 송신 및 50ms 미만 고속 송신을 금지하나, 고객사 신규 사양은 20ms 고정 주기를 요구함.",
        },
        {
            "id": "CONF-H03",
            "pair": ["OBC-SAF-005", "OBC-OEM-010"],
            "severity": "Critical",
            "conflict_type": "고전압 커넥터 잠금 해제 인터록 충돌",
            "summary": "기능안전 사양은 >1A 또는 >60V 상태에서 사용자 입력과 무관하게 커넥터 잠금 해제를 절대 금지하나, 고객사 사양은 비상 버튼 시 차단 대기 없이 즉시 해제를 요구함.",
        },
        {
            "id": "CONF-H04",
            "pair": ["OBC-SAF-003", "OBC-OEM-011"],
            "severity": "Critical",
            "conflict_type": "SiC 과온 보호 영구 래치 vs 자동 재개 충돌",
            "summary": "기능안전 사양은 150℃ 과온 시 IG 사이클까지 영구 래치 및 자동 복구 금지를 규정하나, 고객사 사양은 냉각 후 10s 뒤 이그니션 사이클 없이 자동 재충전을 요구함.",
        },
        {
            "id": "CONF-H05",
            "pair": ["OBC-SAF-006", "OBC-OEM-012"],
            "severity": "Major",
            "conflict_type": "UDS 보안 인증($27) 필수 vs EOL 생략 충돌",
            "summary": "사이버보안 사양은 공장 EOL 포함 예외 없이 $27 Level 0x03 인증을 필수로 규정하나, 고객사 사양은 공장 EOL에서 $27 생략 후 즉시 쓰기를 요구함.",
        },
        {
            "id": "CONF-H06",
            "pair": ["OBC-STD-007", "OBC-OEM-013"],
            "severity": "Critical",
            "conflict_type": "RCD 누설전류 차단 시간 충돌 (40ms 이내 vs 최소 500ms 지연)",
            "summary": "표준은 30mA AC/6mA DC 누설 감지 시 40ms 이내 차단을 요구하나, 고객사 사양은 오동작 방지를 위해 최소 500ms 디바운스 지연 후 차단을 요구함.",
        },
        {
            "id": "CONF-H07",
            "pair": ["OBC-SAF-007", "OBC-OEM-014"],
            "severity": "Critical",
            "conflict_type": "CAN 0x210 타임아웃 Failsafe 충돌 (500ms 차단 vs 3000ms 유지)",
            "summary": "기능안전 사양은 0x210 500ms 미수신 시 즉시 Safe-Stop 및 릴레이 개방을 요구하나, 고객사 사양은 최소 3000ms 동안 충전 유지를 요구함.",
        },
        {
            "id": "CONF-H08",
            "pair": ["OBC-STD-008", "OBC-OEM-001"],
            "severity": "Critical",
            "conflict_type": "커넥터 미잠금 상태 State C 진입 금지 vs 허용 충돌",
            "summary": "표준은 미잠금 시 IEC 61851 State C 진입을 금지하나, 고객사 신규 사양은 잠금 고장 시에도 미잠금 상태로 State C(3.3kW) 진입 허용을 요구함.",
        },
        {
            "id": "CONF-H09",
            "pair": ["OBC-STD-005", "OBC-OEM-002"],
            "severity": "Major",
            "conflict_type": "냉각수 60~70℃ 구간 정격 100% 유지 vs 출력 디레이팅 충돌",
            "summary": "표준은 냉각수 70℃까지 감쇄 없이 11kW 100% 연속 유지를 요구하나, 고객사 사양은 60℃ 초과 시 즉시 선형 감쇄해 70℃에서 50% 이하 제한을 의무화함.",
        },
        {
            "id": "CONF-H10",
            "pair": ["OBC-SAF-004", "OBC-STD-002"],
            "severity": "Critical",
            "conflict_type": "CP State C→B 전류 차단 시간 충돌 (100ms 이내 vs 최소 1500ms 램프다운)",
            "summary": "기능안전 사양은 CP State C→B 천이 시 100ms 이내 0A 완전 차단을 요구하나, 표준 사양은 플리커 방지를 위해 최소 1500ms 이상 완만한 램프다운을 요구함.",
        },
    ]

    hard_negatives = [
        {"id": "HN-H01", "pair": ["OBC-STD-001", "OBC-OEM-003"], "reason": "정상 AC 입력 범위(180~264V)와 과전압 보호 임계치(>275V)의 정상 계층"},
        {"id": "HN-H02", "pair": ["OBC-STD-006", "OBC-SAF-002"], "reason": "정상 충전 중 DC 출력(250~850V)과 충전 종료 후 능동 방전(≤60V)은 서로 다른 운전 상태"},
        {"id": "HN-H03", "pair": ["OBC-STD-004", "OBC-OEM-007"], "reason": "정격 정상 부하(PF/THD)와 극저온(-20℃) 초기 기동 3s 소프트 스타트 과도 구간의 정상 분리"},
        {"id": "HN-H04", "pair": ["OBC-STD-003", "OBC-OEM-002"], "reason": "PP 케이블 정격 전류 상한과 냉각수 열적 디레이팅은 상호 보완적(최솟값 적용) 제한"},
        {"id": "HN-H05", "pair": ["OBC-SAF-001", "OBC-STD-007"], "reason": "HV 절연저항(500Ω/V) 감시와 AC/DC RCD 누설전류(30mA/6mA) 차단은 독립된 보호 계층"},
        {"id": "HN-H06", "pair": ["OBC-OEM-005", "OBC-STD-009"], "reason": "고장 경고등 프레임(0x322)과 충전 상태 프레임(0x321)은 서로 다른 CAN ID"},
        {"id": "HN-H07", "pair": ["OBC-OEM-006", "OBC-SAF-006"], "reason": "UDS 진단 세션·DTC 읽기/삭제와 EEPROM 캘리브레이션 쓰기 보안 인증($27)의 정상 기능 분리"},
        {"id": "HN-H08", "pair": ["OBC-SAF-003", "OBC-OEM-002"], "reason": "냉각수 60℃ 1차 출력 디레이팅과 SiC 접합부 150℃ 최종 하드 컷오프의 다층 열 보호"},
        {"id": "HN-H09", "pair": ["OBC-SAF-007", "OBC-STD-009"], "reason": "VCU 명령 수신 프레임(0x210) 타임아웃과 OBC 상태 송신 프레임(0x321) 주기의 독립 기능"},
        {"id": "HN-H10", "pair": ["OBC-STD-008", "OBC-SAF-005"], "reason": "충전 개시 전 커넥터 잠금 확인과 충전 중 통전 시 잠금 해제 금지의 상호 보완 안전 로직"},
    ]

    diff_labels = {
        "OBC-STD-001": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-STD-002": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-STD-003": {"status": "UNCHANGED", "subtype": "wording_or_format_only"},
        "OBC-STD-004": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-STD-005": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-STD-006": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-STD-007": {"status": "UNCHANGED", "subtype": "wording_or_format_only"},
        "OBC-STD-008": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-STD-009": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-STD-010": {"status": "DELETED", "subtype": "removed_in_v2"},
        "OBC-OEM-001": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-OEM-002": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-OEM-003": {"status": "UNCHANGED", "subtype": "wording_or_format_only"},
        "OBC-OEM-004": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-OEM-005": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-OEM-006": {"status": "UNCHANGED", "subtype": "exact_hash"},
        "OBC-OEM-007": {"status": "MODIFIED", "subtype": "semantic_change"},
        "OBC-OEM-008": {"status": "DELETED", "subtype": "removed_in_v2"},
        "OBC-SAF-001": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-002": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-003": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-004": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-005": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-006": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-SAF-007": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-009": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-010": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-011": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-012": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-013": {"status": "ADDED", "subtype": "new_in_v2"},
        "OBC-OEM-014": {"status": "ADDED", "subtype": "new_in_v2"},
    }

    # 파싱 & ID 무결성 100% 사전 검증
    v1_cards = parse_directory(OUT_V1, version="v1")
    v2_cards = parse_directory(OUT_V2, version="v2")
    v1_ids = {c.req_id for c in v1_cards}
    v2_ids = {c.req_id for c in v2_cards}

    assert len(v1_cards) == 18, f"v1 건수 오류: {len(v1_cards)}"
    assert len(v2_cards) == 29, f"v2 건수 오류: {len(v2_cards)}"

    for c in conflicts:
        a, b = c["pair"]
        assert a in v2_ids and b in v2_ids, f"모순 ID 누락: {c['id']} -> {c['pair']}"
    for h in hard_negatives:
        a, b = h["pair"]
        assert a in v2_ids and b in v2_ids, f"Hard Negative ID 누락: {h['id']} -> {h['pair']}"

    all_diff_ids = v1_ids | v2_ids
    assert set(diff_labels.keys()) == all_diff_ids, (
        f"Diff 라벨 ID 불일치: extra={set(diff_labels.keys()) - all_diff_ids}, missing={all_diff_ids - set(diff_labels.keys())}"
    )

    gt = {
        "domain": "EV On-Board Charger (OBC) — Unseen Hold-out Evaluation Set",
        "v1_total": len(v1_cards),
        "v2_total": len(v2_cards),
        "conflicts": conflicts,
        "non_conflicts_hard_negative": hard_negatives,
        "diff_labels": diff_labels,
    }
    GT_PATH.write_text(json.dumps(gt, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[PASS] Unseen OBC Hold-out 생성 완료: v1={len(v1_cards)}건, v2={len(v2_cards)}건")
    print(f"[PASS] 정답지 ID 무결성 100%: 모순 {len(conflicts)}건, Hard Negative {len(hard_negatives)}건, Diff {len(diff_labels)}건")
    for label, cards in [("v1", v1_cards), ("v2", v2_cards)]:
        by_doc: Dict[str, int] = {}
        for c in cards:
            by_doc[c.source_doc] = by_doc.get(c.source_doc, 0) + 1
        print(f"   - {label}: {by_doc}")


if __name__ == "__main__":
    build_dataset()
