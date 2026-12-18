"""
V-SPEC 단일 HTML 번들 생성기 (서버 없이 더블클릭만으로 100% 동작).

public/index.html + public/styles.css + public/app.js + public/data/vspec_data.json을
하나의 독립 파일 `dist/V-SPEC_Standalone.html`로 병합합니다.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"
DIST_PATH = ROOT_DIR / "dist" / "V-SPEC_Standalone.html"


def _escape_script_close(text: str) -> str:
    return text.replace("</script>", "<\\/script>").replace("</SCRIPT>", "<\\/SCRIPT>")


def build_standalone() -> Path:
    html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    css = (PUBLIC_DIR / "styles.css").read_text(encoding="utf-8")
    js = (PUBLIC_DIR / "app.js").read_text(encoding="utf-8")
    data_raw = (PUBLIC_DIR / "data" / "vspec_data.json").read_text(encoding="utf-8")

    # JSON 무결성 확인
    json.loads(data_raw)

    style_tag = f"<style>\n{css}\n</style>"
    inline_data_tag = f"<script>\nwindow.__VSPEC_INLINE_DATA__ = {_escape_script_close(data_raw)};\n</script>"
    inline_js_tag = f"<script>\n{_escape_script_close(js)}\n</script>"

    bundled = html.replace('<link rel="stylesheet" href="./styles.css" />', style_tag)
    bundled = bundled.replace(
        '<script defer src="./app.js"></script>',
        f"{inline_data_tag}\n{inline_js_tag}",
    )

    DIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DIST_PATH.write_text(bundled, encoding="utf-8")

    size = DIST_PATH.stat().st_size
    print(f"[OK] Generated {DIST_PATH} ({size:,} bytes / {size / 1024:.1f} KB)")
    return DIST_PATH


if __name__ == "__main__":
    build_standalone()
