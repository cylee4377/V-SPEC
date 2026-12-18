"""
통합 사양서 구조화 파서 (PDF / RST / DOCX -> 표준 요구사항 JSON 카드)

지원 문서:
1. AUTOSAR 공식 PDF: [SRS_모듈_번호] / [RS_모듈_번호] 블록 파싱
2. foxBMS 2 공식 RST 사양서: 모듈 및 기능 섹션 단위 파싱 (안정적 ID 부여)
3. RIT-EVT EV BMS 공식 RST SRS: 기능·인터페이스·비기능 요구사항 섹션 파싱
4. Word (.docx) 사양서: BMS_SRS_v1.0.docx 및 업로드형 표 기반 CRS 파싱
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

import docx
from pypdf import PdfReader


# =====================================================================
# 1. 표준 요구사항 카드 스키마
# =====================================================================
@dataclass
class RequirementCard:
    """모든 문서 포맷을 통일해 표현하는 표준 요구사항 객체."""

    req_id: str
    source_doc: str
    version: str
    domain: str
    section: str
    title: str
    description: str
    parameters: List[str] = field(default_factory=list)
    asil: str = ""
    parent_crs_id: str = ""
    verification: str = ""
    status: str = "valid"
    trace_refs: List[str] = field(default_factory=list)
    normalized_hash: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# =====================================================================
# 2. 공통 유틸리티 (수치 추출, 텍스트 정규화, 해시 생성)
# =====================================================================
# 음수 부호([-+]?), 비단어 단위(%, ℃, °C, Ω), 한국어 조사 결합("4.25V를", "10ms마다") 모두 매칭
_PARAM_REGEX = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    r"[-+]?\d+(?:\.\d+)?\s*(?:mV|V|mA|A|ms|us|µs|s|Hz|kHz|MHz|kBd|Mbd|Mbps|kbps|KB|MB|GB|B|bits?|℃|°C|kΩ|MΩ|Ω|%)"
    r"|0x[0-9A-Fa-f]+"
    r"|\$[0-9A-Fa-f]{2,4}"
    r"|ASIL-[ABCD]"
    r"|QM"
    r"|NRC\s*0x[0-9A-Fa-f]+"
    r")(?![A-Za-z0-9_])"
)


def extract_parameters(text: str) -> List[str]:
    """텍스트에서 핵심 수치·단위·진단코드·ASIL 등급을 중복 없이 추출합니다."""
    if not text:
        return []
    seen = set()
    params: List[str] = []
    for match in _PARAM_REGEX.findall(text):
        cleaned = re.sub(r"\s+", " ", match.strip())
        if cleaned not in seen:
            seen.add(cleaned)
            params.append(cleaned)
    return params


def normalize_text(text: str) -> str:
    """버전 간 해시 비교(1단계 완전 일치 필터)를 위해 포맷·특수기호·따옴표 노이즈를 정규화합니다."""
    if not text:
        return ""
    # 하이픈 줄바꿈 복원 (예: "de-\nbounce" -> "debounce")
    s = re.sub(r"-\s*\n\s*", "", text)
    # 스마트 따옴표·특수 불릿·페이지 마커 정규화
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = re.sub(r"[•◦▪●–—▽∇∆\uf0b7\uf0a7]", " ", s)
    # PDF 목록 기호 차이(o / - / *) 및 구두점 미세 차이 제거
    s = re.sub(r"(?:^|\s)[o\-*]\s+", " ", s)
    s = re.sub(r"[^\w\s.%℃°/+-]", " ", s)
    # 소문자화 및 연속 공백 단일화
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def compute_normalized_hash(title: str, description: str) -> str:
    """제목과 본문의 정규화 텍스트 기반 SHA-256 해시(앞 16자리)를 생성합니다."""
    payload = f"{normalize_text(title)}||{normalize_text(description)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def infer_domain(doc_name: str, section: str = "", text: str = "", req_id: str = "") -> str:
    """요구사항 ID 접두사·문서명·섹션 키워드를 바탕으로 15번 과제 5대 영역을 추론합니다."""
    rid = req_id.upper()
    if "-BSW-" in rid:
        return "BSW"
    if "-CAN-" in rid or rid.startswith("SRS_CAN"):
        return "CAN"
    if "-WRN-" in rid:
        return "Warning"
    if "-DIAG-" in rid or rid.startswith("RS_DIAG"):
        return "Diagnostics"
    if "-FS-" in rid:
        return "Failsafe"
    if "-NFR-" in rid:
        return "NFR"

    combined = f"{doc_name} {section} {text[:300]}".lower()
    if "can" in doc_name.lower() or "srs_can" in combined:
        return "CAN"
    if "diag" in doc_name.lower() or "rs_diag" in combined:
        return "Diagnostics"
    if any(k in combined for k in ["failsafe", "safety", "contactor", "interlock", "hvil", "bms ok", "error", "fuse"]):
        return "Failsafe"
    if any(k in combined for k in ["warning", "경고", "notification", "emergencyshutoff", "thermal issues", "voltage issues"]):
        return "Warning"
    if any(k in combined for k in ["diagnostic", "진단", "dtc", "uds", "debounce", "fault memory"]):
        return "Diagnostics"
    if any(k in combined for k in ["can ", "canopen", "heartbeat", "bus-off", "communication"]):
        return "CAN"
    if any(k in combined for k in ["memory", "flash", "ram", "nonfunctional", "비기능", "constraint", "power loss"]):
        return "NFR"
    return "BSW"


# =====================================================================
# 3. AUTOSAR 공식 PDF 파서
# =====================================================================
_AUTOSAR_HEADER_FOOTER_PATTERNS = [
    re.compile(r"^\d+\s+of\s+\d+\s+Document ID.*$", re.MULTILINE),
    re.compile(r"^Requirements on [^\n]{2,120}\s*$", re.MULTILINE),
    re.compile(r"^AUTOSAR\s+(?:CP|FO)\s+R\d{2}-\d{2}\s*$", re.MULTILINE),
    re.compile(r"^[∆∇]\s*$", re.MULTILINE),
]

# 목차(TOC)나 개정 이력의 [ID] 오탐을 막기 위해 제목 구간에 '[' 또는 '⌈'가 없고 3~350자 이내인 실제 정의 블록만 매칭
_AUTOSAR_REQ_BLOCK_RE = re.compile(
    r"\[((?:SRS|RS)_[A-Za-z0-9]+_\d+)\]\s*((?:[^⌈\[\]]|\[\d+\]){3,350}?)\s*⌈(.*?)⌋\s*\(([^)]*)\)",
    re.DOTALL,
)


def _clean_autosar_text(raw: str) -> str:
    """AUTOSAR PDF 페이지 헤더·푸터·줄바꿈 노이즈를 제거합니다."""
    text = raw
    for pat in _AUTOSAR_HEADER_FOOTER_PATTERNS:
        text = pat.sub("", text)
    # 페이지 번호 단독 라인 제거
    text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.MULTILINE)
    return text


def parse_autosar_pdf(file_path: str | Path, version: str = "v2") -> List[RequirementCard]:
    """AUTOSAR 공식 PDF 문서에서 요구사항 블록([ID] Title ⌈ ... ⌋(refs))을 추출합니다."""
    path = Path(file_path)
    reader = PdfReader(str(path))
    full_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    cleaned_text = _clean_autosar_text(full_text)

    name = path.name.lower()
    module_domains = {"eth": "Ethernet", "lin": "LIN", "wdg": "Failsafe",
                      "watchdog": "Failsafe", "mode": "BSW"}
    if "can" in name:
        doc_domain = "CAN"
    elif "diag" in name:
        doc_domain = "Diagnostics"
    else:
        doc_domain = next((d for key, d in module_domains.items() if key in name), None)
    cards: List[RequirementCard] = []
    seen_ids = set()

    for match in _AUTOSAR_REQ_BLOCK_RE.finditer(cleaned_text):
        req_id = match.group(1).strip()
        if req_id in seen_ids:
            continue
        seen_ids.add(req_id)

        title = re.sub(r"-\s*\n\s*", "", match.group(2))
        title = re.sub(r"\s+", " ", title).strip()
        body = match.group(3).strip()
        refs_raw = match.group(4).strip()
        trace_refs = [r.strip() for r in re.split(r"[,\s]+", refs_raw) if r.strip()]

        # Type: valid / obsolete 판별 (AUTOSAR 폐기 항목 추적용)
        type_match = re.search(r"Type:\s*(\w+)", body, re.IGNORECASE)
        req_status = "valid"
        if type_match and type_match.group(1).lower() in {"obsolete", "removed", "draft"}:
            req_status = "obsolete" if type_match.group(1).lower() in {"obsolete", "removed"} else type_match.group(1).lower()

        # Description 필드 우선 추출 (없으면 전체 본문 사용)
        desc_match = re.search(
            r"Description:\s*(.*?)(?:\n\s*(?:Rationale|Use Case|AppliesTo|Dependencies|Supporting\s*Material):|\Z)",
            body,
            re.DOTALL,
        )
        if desc_match:
            description = desc_match.group(1).strip()
        else:
            description = re.sub(r"^Type:\s*\w+\s*", "", body).strip()

        description = re.sub(r"-\s*\n\s*", "", description)
        description = re.sub(r"\s+", " ", description).strip()

        # 본문이 비었거나 '–' / '-' / 'obsolete'만 남은 경우 폐기(obsolete)로 판정
        if description in {"", "-", "–", "--"} or description.lower().startswith("obsolete"):
            req_status = "obsolete"

        params = extract_parameters(f"{title} {description}")
        norm_hash = compute_normalized_hash(title, description)

        module = req_id.split("_")[1].lower()
        domain = doc_domain or next((d for key, d in module_domains.items() if module.startswith(key)), None)
        if not domain:
            domain = infer_domain(path.name, title, description, req_id)

        cards.append(
            RequirementCard(
                req_id=req_id,
                source_doc=path.name,
                version=version,
                domain=domain,
                section=f"AUTOSAR {domain}",
                title=title,
                description=description,
                parameters=params,
                status=req_status,
                trace_refs=trace_refs,
                normalized_hash=norm_hash,
            )
        )

    return cards


# =====================================================================
# 4. RST 파서 (foxBMS 2 / RIT-EVT EV BMS)
# =====================================================================
_FOX_SKIP_TITLES = {
    "module files",
    "driver",
    "configuration",
    "unit test",
    "further reading",
}

_RIT_SKIP_TITLES = {
    "software requirements specification for dev1 battery management system",
    "introduction",
    "purpose",
    "document conventions",
    "intended audience and reading suggestions",
    "overview",
    "overall description",
    "product perspective",
    "site adaptation",
    "user classes and characteristics",
    "user documentation",
    "assumptions and dependencies",
    "apportioning of requirements",
    "appendix",
    "glossary",
    "references",
    "revision",
}


def _clean_rst_body(raw: str) -> str:
    """RST 지시문(.. include::, .. _label:, .. figure:: 등)을 제거하고 순수 텍스트만 남깁니다."""
    lines = []
    skip_directive_block = False
    for line in raw.splitlines():
        stripped = line.strip()
        if re.match(r"^\.\.\s+(?:include|figure|image|toctree|literalinclude|code-block|graphviz|note|warning|_|c:)", stripped):
            skip_directive_block = True
            continue
        if skip_directive_block:
            if stripped == "" or line.startswith("   ") or line.startswith("\t"):
                if stripped.startswith(":") or stripped == "":
                    continue
                # 일반 본문(예: .. note:: 아래 내용)이면 살림
                skip_directive_block = False
            else:
                skip_directive_block = False
        # 인라인 RST 마크업 정리 (``code`` -> code, :ref:`label` -> label, |macro| -> macro)
        cleaned = re.sub(r"``([^`]+)``", r"\1", line)
        cleaned = re.sub(r":[a-zA-Z0-9_-]+:`([^`]+)`", r"\1", cleaned)
        cleaned = re.sub(r"\|([a-zA-Z0-9_-]+)\|", r"\1", cleaned)
        lines.append(cleaned)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def _slugify(text: str) -> str:
    """섹션 제목을 안정적인 영문 대문자 슬러그로 변환합니다."""
    # foxBMS 버전 간 매크로명 차이(|ti-halcogen| <-> |halcogen|)만 특정 치환
    s = re.sub(r"\|ti-halcogen\|", "halcogen", text.lower())
    s = s.replace("|", "")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s.upper()[:40]


def _extract_rst_sections(text: str) -> List[tuple[str, str]]:
    """RST 텍스트에서 (제목, 본문) 섹션 목록을 순서대로 추출합니다."""
    lines = text.splitlines()
    headings: List[tuple[int, str]] = []
    for i in range(1, len(lines)):
        underline = lines[i].strip()
        title_line = lines[i - 1].strip()
        if (
            re.match(r"^[=\-~^]{4,}$", underline)
            and title_line
            and not title_line.startswith(("Source:", "##", "=="))
            and len(underline) >= min(len(title_line), 4)
        ):
            headings.append((i - 1, title_line))

    sections: List[tuple[str, str]] = []
    for idx, (line_no, title) in enumerate(headings):
        start = line_no + 2
        end = headings[idx + 1][0] if idx + 1 < len(headings) else len(lines)
        body = _clean_rst_body("\n".join(lines[start:end]))
        sections.append((title, body))
    return sections


def parse_foxbms_rst(file_path: str | Path, version: str = "v2") -> List[RequirementCard]:
    """foxBMS 2 통합 RST 사양서를 모듈 및 기능 섹션 단위로 파싱합니다."""
    path = Path(file_path)
    raw = path.read_text(encoding="utf-8", errors="ignore")

    # 모듈 배너(## <Title>) 기준으로 1차 분할
    module_chunks = re.split(r"={20,}\s*\n##\s+([^\n]+)\nSource:[^\n]+\n={20,}", raw)
    cards: List[RequirementCard] = []

    module_code_map = [
        ("bms", "BMS", "Failsafe"),
        ("can", "CAN", "CAN"),
        ("diag", "DIAG", "Diagnostics"),
        ("contactor", "CONT", "Failsafe"),
        ("interlock", "ILCK", "Failsafe"),
    ]

    # module_chunks: [preamble, mod1_title, mod1_body, mod2_title, mod2_body, ...]
    for i in range(1, len(module_chunks), 2):
        mod_title = module_chunks[i].strip()
        mod_body = module_chunks[i + 1] if i + 1 < len(module_chunks) else ""

        mod_code, default_domain = "SYS", "BSW"
        for key, code, dom in module_code_map:
            if key in mod_title.lower():
                mod_code, default_domain = code, dom
                break

        for sec_title, sec_body in _extract_rst_sections(mod_body):
            if sec_title.lower() in _FOX_SKIP_TITLES:
                continue
            if len(sec_body) < 40:
                continue

            slug = _slugify(sec_title)
            req_id = f"FOX-{mod_code}-{slug}"
            # 제목·본문으로 세부 영역 보정
            domain = default_domain
            if "warning" in sec_body.lower() or "emergencyshutoff" in sec_body.lower():
                domain = "Warning" if mod_code == "DIAG" else default_domain

            description = re.sub(r"\s+", " ", sec_body).strip()
            params = extract_parameters(f"{sec_title} {description}")
            norm_hash = compute_normalized_hash(sec_title, description)

            cards.append(
                RequirementCard(
                    req_id=req_id,
                    source_doc=path.name,
                    version=version,
                    domain=domain,
                    section=f"foxBMS 2 / {mod_title}",
                    title=sec_title,
                    description=description,
                    parameters=params,
                    normalized_hash=norm_hash,
                )
            )

    return cards


def parse_rit_evt_rst(file_path: str | Path, version: str = "v2") -> List[RequirementCard]:
    """RIT-EVT EV BMS 공식 SRS(.rst)에서 요구사항 섹션별 카드를 추출합니다."""
    path = Path(file_path)
    raw = path.read_text(encoding="utf-8", errors="ignore")

    cards: List[RequirementCard] = []
    seq = 1
    seen_slugs = set()

    for sec_title, sec_body in _extract_rst_sections(raw):
        if sec_title.lower() in _RIT_SKIP_TITLES:
            continue
        if len(sec_body) < 40:
            continue

        slug = _slugify(sec_title)
        if slug in seen_slugs:
            slug = f"{slug}_{seq}"
        seen_slugs.add(slug)

        domain = infer_domain(path.name, sec_title, sec_body)
        # 순번 대신 안정적인 슬러그 기반 ID 부여 (파서 변경 시에도 정답지 ID 유지)
        req_id = f"RIT-{slug}"
        seq += 1

        description = re.sub(r"\s+", " ", sec_body).strip()
        params = extract_parameters(f"{sec_title} {description}")
        norm_hash = compute_normalized_hash(sec_title, description)

        cards.append(
            RequirementCard(
                req_id=req_id,
                source_doc=path.name,
                version=version,
                domain=domain,
                section=f"RIT-EVT / {sec_title}",
                title=sec_title,
                description=description,
                parameters=params,
                normalized_hash=norm_hash,
            )
        )

    return cards


# =====================================================================
# 5. Word (.docx) 파서 (BMS_SRS_v1.0.docx 및 업로드형 표 기반 CRS)
# =====================================================================
def parse_docx(file_path: str | Path, version: str = "baseline_srs") -> List[RequirementCard]:
    """Word 문서의 표(Table)에서 요구사항 행을 추출해 표준 JSON 카드로 변환합니다."""
    path = Path(file_path)
    doc = docx.Document(str(path))
    cards: List[RequirementCard] = []

    # 문서 내 Heading과 Table 순서를 매핑하기 위해 XML 블록 순회
    current_heading = "General"
    table_iter = iter(doc.tables)

    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            # Heading 스타일인지 확인 (w:t 노드만 추출해 중복 텍스트 방지)
            p_style = child.xpath("./w:pPr/w:pStyle/@w:val")
            if p_style and p_style[0].startswith("Heading"):
                text = "".join(child.xpath(".//w:t/text()")).strip()
                if text:
                    current_heading = text
        elif tag == "tbl":
            table = next(table_iter, None)
            if table is None or len(table.rows) < 2:
                continue

            headers = [c.text.strip() for c in table.rows[0].cells]
            header_joined = " ".join(headers).lower()
            # 요구사항 표 판별: 첫 열에 'req id' 또는 'crs id'가 포함됨
            if not any(k in headers[0].lower() for k in ["req id", "crs id", "id"]):
                continue
            if "버전" in header_joined or "약어" in header_joined or "문서 번호" in header_joined:
                continue

            # 열 인덱스 자동 탐색 (8열 표준 및 일반 6열 CRS 표 모두 호환)
            def _find_col(keywords: List[str]) -> Optional[int]:
                for idx, h in enumerate(headers):
                    hl = h.lower()
                    if any(k in hl for k in keywords):
                        return idx
                return None

            idx_id = 0
            idx_parent = _find_col(["상위", "parent", "crs id"]) if "req id" in headers[0].lower() else None
            idx_title = _find_col(["세부 항목", "항목", "제목", "title", "구분"])
            idx_desc = _find_col(["내용", "상세", "description"])
            idx_param = _find_col(["파라미터", "조건", "parameter"])
            idx_asil = _find_col(["asil", "우선순위"])
            idx_verif = _find_col(["검증", "verification"])
            idx_ref = _find_col(["출처", "레퍼런스", "reference"])

            for row in table.rows[1:]:
                vals = [c.text.strip().replace("\n", " ") for c in row.cells]
                req_id = vals[idx_id] if idx_id < len(vals) else ""
                if not req_id:
                    continue

                title = vals[idx_title] if idx_title is not None and idx_title < len(vals) else req_id
                desc = vals[idx_desc] if idx_desc is not None and idx_desc < len(vals) else ""
                param_cell = vals[idx_param] if idx_param is not None and idx_param < len(vals) else ""
                asil = vals[idx_asil] if idx_asil is not None and idx_asil < len(vals) else ""
                parent_id = vals[idx_parent] if idx_parent is not None and idx_parent < len(vals) else ""
                verif = vals[idx_verif] if idx_verif is not None and idx_verif < len(vals) else ""
                ref_cell = vals[idx_ref] if idx_ref is not None and idx_ref < len(vals) else ""

                params = extract_parameters(f"{desc} {param_cell} {asil}")
                trace_refs = [r.strip() for r in re.split(r"[,;/\s]+", ref_cell) if r.strip()]
                domain = infer_domain(path.name, current_heading, f"{req_id} {title} {desc}", req_id=req_id)

                cards.append(
                    RequirementCard(
                        req_id=req_id,
                        source_doc=path.name,
                        version=version,
                        domain=domain,
                        section=current_heading,
                        title=title,
                        description=desc,
                        parameters=params,
                        asil=asil,
                        parent_crs_id=parent_id,
                        verification=verif,
                        trace_refs=trace_refs,
                        normalized_hash=compute_normalized_hash(title, desc),
                    )
                )

    return cards


# =====================================================================
# 6. 통합 진입점 (웹 대시보드 & CLI 공용)
# =====================================================================
def parse_file(file_path: str | Path, version: str = "v2") -> List[RequirementCard]:
    """파일 확장자와 문서 성격을 자동 판별하여 표준 RequirementCard 리스트를 반환합니다."""
    path = Path(file_path)
    ext = path.suffix.lower()
    name_lower = path.name.lower()

    if ext == ".pdf":
        return parse_autosar_pdf(path, version=version)
    if ext == ".rst":
        if "foxbms" in name_lower:
            return parse_foxbms_rst(path, version=version)
        return parse_rit_evt_rst(path, version=version)
    if ext == ".docx":
        return parse_docx(path, version=version)
    raise ValueError(f"지원하지 않는 파일 형식입니다: {path.name}")


def parse_directory(dir_path: str | Path, version: str) -> List[RequirementCard]:
    """폴더 내 모든 지원 문서(.pdf, .rst, .docx)를 일괄 파싱합니다."""
    folder = Path(dir_path)
    all_cards: List[RequirementCard] = []
    for file_path in sorted(folder.iterdir()):
        if file_path.is_file() and file_path.suffix.lower() in {".pdf", ".rst", ".docx"}:
            all_cards.extend(parse_file(file_path, version=version))
    return all_cards


def save_cards_json(cards: List[RequirementCard], out_path: str | Path) -> None:
    """파싱된 RequirementCard 리스트를 JSON 파일로 저장합니다."""
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as f:
        json.dump([c.to_dict() for c in cards], f, ensure_ascii=False, indent=2)


def compute_quick_hash_diff(v1_cards: List[RequirementCard], v2_cards: List[RequirementCard]) -> dict:
    """
    1단계 결정론적(해시 기반) 변경분 통계를 계산합니다.
    (완전 일치 UNCHANGED 항목은 LLM 호출 없이 즉시 필터링)
    """
    v1_map = {c.req_id: c for c in v1_cards}
    v2_map = {c.req_id: c for c in v2_cards}

    unchanged, modified_candidates, added, deleted = [], [], [], []

    for req_id, c2 in v2_map.items():
        if req_id not in v1_map:
            if c2.status != "obsolete":
                added.append(req_id)
        else:
            c1 = v1_map[req_id]
            # v1(valid) -> v2(obsolete) 폐기 전환은 DELETED로 정확히 분류
            if c1.status != "obsolete" and c2.status == "obsolete":
                deleted.append(req_id)
            elif c1.normalized_hash == c2.normalized_hash and c1.status == c2.status:
                unchanged.append(req_id)
            else:
                modified_candidates.append(req_id)

    for req_id, c1 in v1_map.items():
        if req_id not in v2_map and c1.status != "obsolete":
            deleted.append(req_id)

    return {
        "v1_total": len(v1_cards),
        "v2_total": len(v2_cards),
        "unchanged_exact": len(unchanged),
        "modified_candidates": len(modified_candidates),
        "added": len(added),
        "deleted": len(deleted),
        "llm_skip_ratio_pct": round(len(unchanged) / max(len(v2_cards), 1) * 100, 1),
        "sample_modified_ids": modified_candidates[:10],
        "sample_added_ids": added[:10],
        "sample_deleted_ids": deleted[:10],
    }


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    v1_cards = parse_directory(base / "data" / "v1_baseline", version="v1")
    v2_cards = parse_directory(base / "data" / "v2_new", version="v2")
    srs_cards = parse_file(base / "BMS_SRS_v1.0.docx", version="baseline_srs")

    save_cards_json(v1_cards, base / "data" / "parsed" / "v1_baseline_cards.json")
    save_cards_json(v2_cards, base / "data" / "parsed" / "v2_new_cards.json")
    save_cards_json(srs_cards, base / "data" / "parsed" / "baseline_srs_cards.json")

    print("=== 파싱 결과 요약 ===")
    for label, cards in [("v1_baseline", v1_cards), ("v2_new", v2_cards), ("BMS_SRS_v1.0", srs_cards)]:
        by_doc = {}
        for c in cards:
            by_doc[c.source_doc] = by_doc.get(c.source_doc, 0) + 1
        print(f"[{label}] 총 {len(cards)}건 -> {by_doc}")

    stats = compute_quick_hash_diff(v1_cards, v2_cards)
    print("\n=== 1단계 해시 기반 v1 ↔ v2 Diff 통계 ===")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
