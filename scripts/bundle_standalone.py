"""
V-SPEC 단일 HTML 번들 생성기 (서버 없이 더블클릭만으로 100% 동작).

public/index.html + public/styles.css + public/ecu_visual.js
+ public/req_graph.js + public/rtm_flow.js + public/app.js
+ public/data/vspec_data.json + public/assets/ecu_*.webp(base64)를
하나의 독립 파일 `dist/V-SPEC_Standalone.html`로 병합합니다.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"
ASSETS_DIR = PUBLIC_DIR / "assets"
DIST_PATH = ROOT_DIR / "dist" / "V-SPEC_Standalone.html"

ECU_ASSET_FILES = {
    "top": "ecu_top.webp",
    "pcb": "ecu_pcb.webp",
    "base": "ecu_base.webp",
    "full": "ecu_full.webp",
}


def _escape_script_close(text: str) -> str:
    return text.replace("</script>", "<\\/script>").replace("</SCRIPT>", "<\\/SCRIPT>")


def _encode_ecu_assets(assets_dir: Path = ASSETS_DIR) -> Dict[str, str]:
    encoded: Dict[str, str] = {}
    for key, filename in ECU_ASSET_FILES.items():
        path = assets_dir / filename
        if path.is_file():
            b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            encoded[key] = f"data:image/webp;base64,{b64}"
    return encoded


def _inline_optional_script(
    html: str,
    script_filename: str,
    script_code: str,
    fallback_parts: list[str],
) -> str:
    if not script_code:
        return html
    inline_tag = f"<script>\n{_escape_script_close(script_code)}\n</script>"
    script_pat = re.compile(
        rf'<script(?:\s+defer)?\s+src=["\']\.\/{re.escape(script_filename)}["\']\s*><\/script>',
        re.IGNORECASE,
    )
    if script_pat.search(html):
        return script_pat.sub(lambda _: inline_tag, html)
    fallback_parts.append(inline_tag)
    return html


def bundle_html_content(
    html: str,
    css: str,
    app_js: str,
    data_raw: str,
    ecu_js: str = "",
    ecu_assets: Dict[str, str] | None = None,
    req_graph_js: str = "",
    rtm_flow_js: str = "",
) -> str:
    # JSON 무결성 확인
    json.loads(data_raw)

    style_tag = f"<style>\n{css}\n</style>"
    inline_data_tag = f"<script>\nwindow.__VSPEC_INLINE_DATA__ = {_escape_script_close(data_raw)};\n</script>"

    assets_tag = ""
    if ecu_assets:
        assets_json = json.dumps(ecu_assets, ensure_ascii=False, separators=(",", ":"))
        assets_tag = f"<script>\nwindow.__VSPEC_ECU_ASSETS__ = {_escape_script_close(assets_json)};\n</script>"

    inline_ecu_tag = f"<script>\n{_escape_script_close(ecu_js)}\n</script>" if ecu_js else ""
    inline_app_tag = f"<script>\n{_escape_script_close(app_js)}\n</script>"

    bundled = re.sub(
        r'<link\s+rel=["\']stylesheet["\']\s+href=["\']\.\/styles\.css["\']\s*\/?>',
        lambda _: style_tag,
        html,
    )

    pre_app_parts: list[str] = [inline_data_tag]

    ecu_script_pat = re.compile(
        r'<script(?:\s+defer)?\s+src=["\']\.\/ecu_visual\.js["\']\s*><\/script>',
        re.IGNORECASE,
    )
    if ecu_script_pat.search(bundled):
        replacement_ecu = "\n".join(p for p in [assets_tag, inline_ecu_tag] if p)
        bundled = ecu_script_pat.sub(lambda _: replacement_ecu, bundled)
    else:
        for p in (assets_tag, inline_ecu_tag):
            if p:
                pre_app_parts.append(p)

    bundled = _inline_optional_script(bundled, "req_graph.js", req_graph_js, pre_app_parts)
    bundled = _inline_optional_script(bundled, "rtm_flow.js", rtm_flow_js, pre_app_parts)

    pre_app = "\n".join(pre_app_parts)

    app_script_pat = re.compile(
        r'<script(?:\s+defer)?\s+src=["\']\.\/app\.js["\']\s*><\/script>',
        re.IGNORECASE,
    )
    bundled = app_script_pat.sub(lambda _: f"{pre_app}\n{inline_app_tag}", bundled)
    return bundled


def build_standalone() -> Path:
    html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    css = (PUBLIC_DIR / "styles.css").read_text(encoding="utf-8")
    app_js = (PUBLIC_DIR / "app.js").read_text(encoding="utf-8")
    data_raw = (PUBLIC_DIR / "data" / "vspec_data.json").read_text(encoding="utf-8")
    ecu_js_path = PUBLIC_DIR / "ecu_visual.js"
    ecu_js = ecu_js_path.read_text(encoding="utf-8") if ecu_js_path.is_file() else ""
    req_graph_path = PUBLIC_DIR / "req_graph.js"
    req_graph_js = req_graph_path.read_text(encoding="utf-8") if req_graph_path.is_file() else ""
    rtm_flow_path = PUBLIC_DIR / "rtm_flow.js"
    rtm_flow_js = rtm_flow_path.read_text(encoding="utf-8") if rtm_flow_path.is_file() else ""
    ecu_assets = _encode_ecu_assets(ASSETS_DIR)

    bundled = bundle_html_content(
        html=html,
        css=css,
        app_js=app_js,
        data_raw=data_raw,
        ecu_js=ecu_js,
        ecu_assets=ecu_assets,
        req_graph_js=req_graph_js,
        rtm_flow_js=rtm_flow_js,
    )

    DIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DIST_PATH.write_text(bundled, encoding="utf-8")

    size = DIST_PATH.stat().st_size
    print(
        f"[OK] Generated {DIST_PATH} ({size:,} bytes / {size / 1024:.1f} KB, "
        f"ecu_assets={len(ecu_assets)}/4, ecu_visual={'yes' if ecu_js else 'no'}, "
        f"req_graph={'yes' if req_graph_js else 'no'}, rtm_flow={'yes' if rtm_flow_js else 'no'})"
    )
    return DIST_PATH


if __name__ == "__main__":
    build_standalone()
