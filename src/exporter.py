"""
산출물 내보내기 모듈 (Word 4종 .docx + 통합 추적성·Q&A Excel .xlsx)

출력 파일:
1. output/BMS_SyRS_v2.0_Draft.docx  (시스템 요구사양서 초안)
2. output/BMS_SRS_v2.0_Draft.docx   (SW 요구사양서 초안)
3. output/BMS_SyRTS_v2.0_Draft.docx (시스템 시험사양서 초안)
4. output/BMS_SRTS_v2.0_Draft.docx  (SW 시험사양서 초안)
5. output/BMS_RTM_v2.0.xlsx         (통합 양방향 추적성 + 고객 Q&A + Diff/영향도 + 4종 요약)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


# =====================================================================
# 1. Word (.docx) 4종 생성 헬퍼 (BMS_SRS_v1.0.docx v1.2 스타일 준용)
# =====================================================================
def _init_styled_doc(title_ko: str, title_en: str, doc_no: str) -> docx.Document:
    doc = docx.Document()
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.5)
        section.right_margin = Inches(0.5)

    normal = doc.styles["Normal"]
    normal.font.name = "Malgun Gothic"
    normal.font.size = Pt(9.0)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Malgun Gothic")

    h1 = doc.styles["Heading 1"]
    h1.font.name = "Malgun Gothic"
    h1.font.size = Pt(13)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    h1._element.rPr.rFonts.set(qn("w:eastAsia"), "Malgun Gothic")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run(f"{title_ko}\n")
    r1.font.size = Pt(16)
    r1.font.bold = True
    r1.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    r2 = p.add_run(f"{title_en}\n")
    r2.font.size = Pt(10)
    r2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    r3 = p.add_run(f"문서 번호: {doc_no}  |  버전: v2.0 Draft (AI 자동 생성)  |  생성일: {date.today().isoformat()}")
    r3.font.size = Pt(8.5)
    r3.font.color.rgb = RGBColor(0x77, 0x77, 0x77)
    return doc


def _add_word_table(doc: docx.Document, headers: List[str], rows: List[List[str]], col_widths: List[float]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
            '</w:tblBorders>'
        )
    )

    for idx, h in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.text = h
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="1B365D"/>'))
        for para in cell.paragraphs:
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in para.runs:
                run.font.bold = True
                run.font.size = Pt(8.0)
                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                run.font.name = "Malgun Gothic"
                run._element.rPr.rFonts.set(qn("w:eastAsia"), "Malgun Gothic")

    for r_idx, row_vals in enumerate(rows):
        is_hold = any("보류" in str(v) for v in row_vals)
        bg = "FFF2CC" if is_hold else ("F7F9FC" if r_idx % 2 == 1 else "FFFFFF")
        for c_idx, val in enumerate(row_vals):
            cell = table.rows[r_idx + 1].cells[c_idx]
            cell.text = str(val)
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg}"/>'))
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(7.8)
                    run.font.name = "Malgun Gothic"
                    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Malgun Gothic")
                    if c_idx == 0:
                        run.font.bold = True

    for row in table.rows:
        for idx, w in enumerate(col_widths):
            row.cells[idx].width = Inches(w)
    doc.add_paragraph("")


def export_four_word_specs(
    spec_result: Dict,
    output_dir: str | Path,
    target_ecu: str = "EV High-Voltage BMS",
) -> Dict[str, str]:
    """SyRS, SRS, SyRTS, SRTS 4종 Word(.docx) 파일을 생성하고 경로 딕셔너리를 반환합니다."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, str] = {}

    # 1. SyRS
    doc_syrs = _init_styled_doc(f"{target_ecu} 시스템 요구사양서 초안 (SyRS)", f"System Requirements Specification for {target_ecu} (v2.0 Draft)", "DOC-ECU-SyRS-002")
    doc_syrs.add_heading("1. 시스템 요구사항 목록", level=1)
    syrs_rows = [
        [r["req_id"], r["parent_crs_id"], r["domain"], r["title"], r["description"], r["parameters"], r["asil"], r["review_status"]]
        for r in spec_result.get("syrs", [])
    ]
    _add_word_table(
        doc_syrs,
        ["SyRS ID", "상위 CRS ID", "영역", "세부 항목", "시스템 요구사항 내용", "파라미터/조건", "ASIL", "검토 상태"],
        syrs_rows,
        [0.8, 0.9, 0.55, 0.9, 2.25, 0.85, 0.45, 0.8],
    )
    p_syrs = out / "BMS_SyRS_v2.0_Draft.docx"
    doc_syrs.save(str(p_syrs))
    paths["syrs"] = str(p_syrs)

    # 2. SRS
    doc_srs = _init_styled_doc(f"{target_ecu} 소프트웨어 요구사양서 초안 (SRS)", f"Software Requirements Specification for {target_ecu} (v2.0 Draft)", "DOC-ECU-SRS-002")
    doc_srs.add_heading("1. 소프트웨어 요구사항 목록", level=1)
    srs_rows = [
        [r["req_id"], r["parent_syrs_id"], r["parent_crs_id"], r["title"], r["description"], r["parameters"], r["asil"], r["verification"], r["review_status"]]
        for r in spec_result.get("srs", [])
    ]
    _add_word_table(
        doc_srs,
        ["SRS ID", "상위 SyRS", "상위 CRS", "세부 항목", "SW 요구사항 내용", "파라미터/조건", "ASIL", "검증", "검토 상태"],
        srs_rows,
        [0.75, 0.75, 0.8, 0.8, 2.0, 0.8, 0.4, 0.5, 0.7],
    )
    p_srs = out / "BMS_SRS_v2.0_Draft.docx"
    doc_srs.save(str(p_srs))
    paths["srs"] = str(p_srs)

    # 3. SyRTS
    doc_syrts = _init_styled_doc(f"{target_ecu} 시스템 시험사양서 초안 (SyRTS)", f"System Requirements Test Specification for {target_ecu} (v2.0 Draft)", "DOC-ECU-SyRTS-002")
    doc_syrts.add_heading("1. 시스템(HILS) 시험 케이스 목록", level=1)
    syrts_rows = [
        [r["test_id"], r["target_req_id"], r["test_type"], r["precondition"], r["input_condition"], r["expected_result"], r["review_status"]]
        for r in spec_result.get("syrts", [])
    ]
    _add_word_table(
        doc_syrts,
        ["SyRTS ID", "대상 SyRS", "시험 유형", "사전 조건", "입력 조건", "기대 결과", "검토 상태"],
        syrts_rows,
        [0.95, 0.8, 0.85, 1.1, 1.5, 1.55, 0.75],
    )
    p_syrts = out / "BMS_SyRTS_v2.0_Draft.docx"
    doc_syrts.save(str(p_syrts))
    paths["syrts"] = str(p_syrts)

    # 4. SRTS
    doc_srts = _init_styled_doc(f"{target_ecu} 소프트웨어 시험사양서 초안 (SRTS)", f"Software Requirements Test Specification for {target_ecu} (v2.0 Draft)", "DOC-ECU-SRTS-002")
    doc_srts.add_heading("1. 소프트웨어 시험 케이스 목록", level=1)
    srts_rows = [
        [r["test_id"], r["target_req_id"], r["test_type"], r["precondition"], r["input_condition"], r["expected_result"], r["review_status"]]
        for r in spec_result.get("srts", [])
    ]
    _add_word_table(
        doc_srts,
        ["SRTS ID", "대상 SRS", "시험 유형", "사전 조건", "입력 조건", "기대 결과", "검토 상태"],
        srts_rows,
        [0.95, 0.8, 0.85, 1.1, 1.5, 1.55, 0.75],
    )
    p_srts = out / "BMS_SRTS_v2.0_Draft.docx"
    doc_srts.save(str(p_srts))
    paths["srts"] = str(p_srts)

    return paths


# =====================================================================
# 2. 통합 Excel (.xlsx) 내보내기 (RTM + 고객 Q&A + Diff/영향도 + 4종 요약)
# =====================================================================
def _write_excel_sheet(wb: openpyxl.Workbook, title: str, headers: List[str], rows: List[List]) -> None:
    ws = wb.create_sheet(title=title)
    hdr_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    hold_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    alt_fill = PatternFill(start_color="F7F9FC", end_color="F7F9FC", fill_type="solid")
    hdr_font = Font(name="Malgun Gothic", size=9.5, bold=True, color="FFFFFF")
    body_font = Font(name="Malgun Gothic", size=9.0)
    thin = Side(border_style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for r_idx, r_vals in enumerate(rows, start=2):
        ws.append([str(v) if v is not None else "" for v in r_vals])
        is_hold = any("보류" in str(v) or "Critical" == str(v) for v in r_vals)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r_idx, column=col_idx)
            cell.font = body_font
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = border
            if is_hold:
                cell.fill = hold_fill
            elif r_idx % 2 == 1:
                cell.fill = alt_fill

    # 열 너비 자동 조정
    for col_idx in range(1, len(headers) + 1):
        max_len = max(len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(1, min(len(rows) + 2, 40)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 45)
    ws.freeze_panes = "A2"


def export_unified_excel(
    spec_result: Dict,
    consistency_result: Optional[Dict],
    diff_result: Optional[Dict],
    output_dir: str | Path,
) -> str:
    """통합 양방향 추적성 + 고객 Q&A + Diff/영향도 + 4종 사양서 Excel(.xlsx) 파일을 생성합니다."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    # 기본 빈 시트 제거
    wb.remove(wb.active)

    # 시트 1: 양방향 추적성 (RTM)
    _write_excel_sheet(
        wb,
        "1_RTM_양방향추적성",
        ["CRS ID", "출처 문서", "영역", "항목명", "SyRS ID", "SRS ID", "SyRTS ID", "SRTS IDs", "ASIL", "검토 상태"],
        [
            [r["crs_id"], r["crs_source_doc"], r["domain"], r["title_ko"], r["syrs_id"], r["srs_id"], r["syrts_id"], r["srts_ids"], r["asil"], r["review_status"]]
            for r in spec_result.get("rtm", [])
        ],
    )

    # 시트 2: 고객 개정 요청서 (Q&A)
    qa_rows = []
    if consistency_result:
        for idx, c in enumerate(consistency_result.get("conflicts", []), start=1):
            qa_rows.append([
                f"QA-{idx:02d}", c.get("severity", ""), c.get("conflict_type", ""),
                c.get("id_a", ""), c.get("doc_a", ""), c.get("id_b", ""), c.get("doc_b", ""),
                c.get("summary", ""), c.get("customer_qa_draft", ""),
            ])
    _write_excel_sheet(
        wb,
        "2_고객_개정요청서_QA",
        ["이슈 번호", "심각도", "충돌 유형", "CRS ID A", "문서 A", "CRS ID B", "문서 B", "모순 요약", "고객사 개정 요청(Q&A) 초안"],
        qa_rows,
    )

    # 시트 3: 변경분 Diff 및 기존 SRS 영향도
    diff_rows = []
    if diff_result:
        impact_map = {imp["crs_id"]: imp for imp in diff_result.get("srs_impacts", [])}
        for d in diff_result.get("diff_items", []):
            if d.get("status") == "UNCHANGED":
                continue
            imp = impact_map.get(d["req_id"], {})
            diff_rows.append([
                d["req_id"], d["status"], d.get("domain", ""), d.get("source_doc", ""),
                d.get("title", ""), d.get("change_summary", ""),
                ", ".join(imp.get("impacted_srs_ids", [])), imp.get("action", ""),
            ])
    _write_excel_sheet(
        wb,
        "3_변경분_Diff_영향도",
        ["CRS ID", "변경 분류", "영역", "출처 문서", "제목", "변경 요약", "영향 기존 SRS IDs", "영향 조치"],
        diff_rows,
    )

    # 시트 4~7: 4종 사양서 요약
    _write_excel_sheet(
        wb, "4_SyRS",
        ["SyRS ID", "상위 CRS ID", "영역", "항목명", "내용", "파라미터", "ASIL", "검토 상태"],
        [[r["req_id"], r["parent_crs_id"], r["domain"], r["title"], r["description"], r["parameters"], r["asil"], r["review_status"]] for r in spec_result.get("syrs", [])],
    )
    _write_excel_sheet(
        wb, "5_SRS",
        ["SRS ID", "상위 SyRS", "상위 CRS", "영역", "항목명", "내용", "파라미터", "ASIL", "검증", "검토 상태"],
        [[r["req_id"], r["parent_syrs_id"], r["parent_crs_id"], r["domain"], r["title"], r["description"], r["parameters"], r["asil"], r["verification"], r["review_status"]] for r in spec_result.get("srs", [])],
    )
    _write_excel_sheet(
        wb, "6_SyRTS",
        ["SyRTS ID", "대상 SyRS", "시험 유형", "사전 조건", "입력 조건", "기대 결과", "검토 상태"],
        [[r["test_id"], r["target_req_id"], r["test_type"], r["precondition"], r["input_condition"], r["expected_result"], r["review_status"]] for r in spec_result.get("syrts", [])],
    )
    _write_excel_sheet(
        wb, "7_SRTS",
        ["SRTS ID", "대상 SRS", "시험 유형", "사전 조건", "입력 조건", "기대 결과", "검토 상태"],
        [[r["test_id"], r["target_req_id"], r["test_type"], r["precondition"], r["input_condition"], r["expected_result"], r["review_status"]] for r in spec_result.get("srts", [])],
    )

    out_path = out / "BMS_RTM_v2.0.xlsx"
    wb.save(str(out_path))
    return str(out_path)
