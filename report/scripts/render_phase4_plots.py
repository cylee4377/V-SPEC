"""Render chapter 6 charts with local Chrome. HTML and SVG stay in memory."""
import base64
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
from urllib.request import urlopen
from xml.sax.saxutils import escape

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report/assets"
INK, SUB, GRID = "#101114", "#525866", "#E5E7EB"
BLUE, SLATE, OLD = "#0055FF", "#64748B", "#94A3B8"
GREEN, SKY, NAVY = "#059669", "#3285FF", "#0F172A"
TOP, BASE = 232, 592


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Plot:
    def __init__(self, title, subtitle, height=760):
        self.parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="HEIGHT">
        <style>text{font-family:"Pretendard Variable","Pretendard","Malgun Gothic",sans-serif}
        .num{font-family:"JetBrains Mono",Consolas,monospace}</style>
        <rect width="1600" height="HEIGHT" fill="#FFFFFF"/>'''.replace("HEIGHT", str(height))]
        self.text(54, 61, title, 33, INK, 700, "start")
        self.text(55, 105, subtitle, 21, SUB, 400, "start")
        self.line(54, 133, 1546, 133, GRID)

    def text(self, x, y, value, size=22, color=INK, weight=600, anchor="middle", mono=False):
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                          f'font-size="{size}" font-weight="{weight}" class="{"num" if mono else ""}">'
                          f'{escape(value)}</text>')

    def line(self, x, y, x2, y2, color, width=1, dash="none"):
        self.parts.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{color}" '
                          f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def legend(self, x, label, color):
        self.parts.append(f'<rect x="{x}" y="162" width="18" height="18" rx="3" fill="{color}"/>')
        self.text(x+28, 178, label, 19, SUB, 600, "start")

    def rect(self, x, y, width, height, color, radius=0):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                          f'rx="{radius}" fill="{color}"/>')

    def finish(self):
        return "".join(self.parts) + "</svg>"


def cross_domain():
    bms = read("eval/eval_metrics.json")
    obc = read("eval/holdout_eval_metrics.json")
    ext = read("eval/external_holdout_metrics.json")
    t1, e2e = ext["track1"], ext["track2"]["e2e"]
    rag = bms["module_a"]["rag_retrieval_coverage"]
    assert rag["total_rag_pairs"] == 942 and rag["conflict_recall_pct"] == 84.62
    assert e2e["checked"] == 36 and e2e["hard_negative_fp"] == 0
    assert t1["validation"]["traceability_coverage"]["target_crs_count"] == 20

    def scores(run, module):
        a = run[module]
        return (run["module_b"]["accuracy_pct"], a["recall_pct"], a["precision_pct"],
                run["module_c_validation"]["traceability_coverage"]["coverage_pct"])

    groups = [
        ("EV BMS", "355건 · 조정", scores(bms, "module_a")),
        ("EV OBC", "29건 · 합성 E2E", scores(obc, "module_a_e2e")),
        ("외부 AUTOSAR", "314/326건 · After", (100*t1["b_accuracy"], 100*e2e["recall"],
          100*e2e["precision"], t1["validation"]["traceability_coverage"]["coverage_pct"])),
    ]
    p = Plot("3개 자동차 제어기 도메인 교차 검증 정량 성과 비교",
             "동일 0~100% 축 기준 · EV BMS(개발·조정 355건) · EV OBC(소규모 합성 29건) · 외부 AUTOSAR(Track 1 314건 / Track 2 After 326건)")
    colors = (BLUE, SKY, GREEN, NAVY)
    metrics = ("Diff 정확도", "모순 재현율", "모순 정밀도", "추적성 커버리지")
    for j, label in enumerate(metrics):
        p.legend(350+242*j, label, colors[j])
    for tick in range(0, 101, 20):
        y = BASE-(BASE-TOP)*tick/100
        p.line(116, y, 1540, y, GRID if tick else SLATE, 1.3)
        p.text(96, y+7, f"{tick}%", 21, SUB, 400, "end", True)
    p.line(116, TOP, 116, BASE, SLATE)
    for i, (name, detail, values) in enumerate(groups):
        center = 354 + 474*i
        for j, value in enumerate(values):
            x = center + (j-1.5)*101
            h = (BASE-TOP)*value/100
            p.rect(x-39, BASE-h, 78, h, colors[j])
            star = "*" if i == 0 and j in (1, 2) else ""
            p.text(x, BASE-h-13, f"{value:.1f}%{star}", 20, INK, 700, mono=True)
        p.text(center, 627, name, 23, INK, 700)
        p.text(center, 657, f"({detail})", 19, SUB, 500)
    p.line(54, 678, 1546, 678, GRID)
    p.text(55, 709, "* EV BMS 모순 재현율·정밀도는 25쌍 판별기 벤치마크 기준(RAG 942쌍 포함률 84.62%).",
           18, SUB, 400, "start")
    p.text(55, 738, "외부 AUTOSAR Track 2 After는 1줄 일반화 후 동일 외부 세트 재측정(36쌍 한도, 음성 오탐 0/6), Track 1 추적성은 예측 변경 상위 20건 표본 기준.",
           18, SUB, 400, "start")
    return p.finish()


def timing():
    ids = [f"OEM-CRS-{i:03d}" for i in range(1, 6)]
    log = next(r for r in read("eval/human_review_log.json")
               if r["target_crs_ids"] == ids and r["time"]["human_review_edit_sec"] == 281.813)
    t, d = log["time"], log["diff"]
    ai, human = t["ai_gen_sec"], t["human_review_edit_sec"]
    assert round(log["ai_total_sec"]*5/log["total_crs"], 3) == ai
    total = (ai+human)/60  # Round only once, after summing the original seconds.
    p = Plot("5건 표본 기준 투입 시간 구성 비교 — 기존 수작업(가정) vs V-SPEC(AI + 사람 검수 실측)",
             f"EV BMS OEM-CRS-001~005 ({d['total_rows']}행 · {d['total_cells']}셀 · 셀 수정률 {d['cell_edit_rate_pct']:.2f}% · 문자 편집률 {d['char_edit_rate_pct']:.2f}%) · 수작업 대조군 없음(N=1 파일럿)", 720)
    p.legend(55, "수작업 상한", SLATE)
    p.legend(248, "수작업 하한", OLD)
    p.legend(460, f"AI 초안 생성 (비례 추정 {ai/60:.2f}분 / {ai:.1f}초)", BLUE)
    p.legend(925, f"사람 검수·수정 (직접 실측 {human/60:.2f}분 / {human:.1f}초)", GREEN)
    left, scale = 326, 5.4
    for tick in range(0, 221, 20):
        x = left+tick*scale
        p.line(x, 215, x, 575, GRID if tick else SLATE, 1.3)
        p.text(x, 607, str(tick), 20, SUB, 500, mono=True)
    p.line(left, 575, left+220*scale, 575, SLATE)
    p.text(920, 640, "투입 시간 (분)", 19, SUB)
    rows = [("기존 수작업 상한", "문헌 가정 40분/건", t["manual_high_min"], SLATE),
            ("기존 수작업 하한", "문헌 가정 20분/건", t["manual_low_min"], OLD),
            ("V-SPEC 활용", "AI 추정 + 사람 실측", total, GREEN)]
    for i, (title, detail, minutes, color) in enumerate(rows):
        y = 270+121*i
        p.text(left-28, y-4, title, 23, INK, 700, "end")
        p.text(left-28, y+25, f"({detail})", 18, SUB, 500, "end")
        if i < 2:
            p.rect(left, y-31, minutes*scale, 62, color)
            p.text(left+minutes*scale+13, y+8, f"{minutes:.1f}분", 22, INK, 700, "start")
        else:
            # The small AI share uses the same linear scale as the manual bars.
            p.rect(left, y-31, ai/60*scale, 62, BLUE)
            p.rect(left+ai/60*scale, y-31, human/60*scale, 62, GREEN)
            p.text(left+minutes*scale+18, y+8, f"총 {total:.2f}분 (건당 {total/5:.2f}분)", 24, INK, 700, "start")
    p.rect(852, 480, 585, 64, "#ECFDF5", 12)
    p.text(1144, 521, f"문헌 가정 대비 예상 절감률 {t['time_reduction_low_pct']:.1f}% ~ {t['time_reduction_high_pct']:.1f}%",
           24, "#047857", 700)
    p.line(54, 659, 1546, 659, GRID)
    p.text(55, 696, f"AI 생성 {ai:.3f}초는 EV BMS 88건 전체 생성 기록({log['ai_total_sec']:.1f}초)을 5/88 비례 배분한 추정값이며, 사람 검수 {human:.3f}초({human/60:.2f}분)는 eval/human_review_log.json의 직접 실측값임.",
           18, SUB, 400, "start")
    return p.finish()


CHECK = """(async()=>{
 await document.fonts.ready;
 const boxes=[...document.querySelectorAll('text')].map(t=>[t.textContent,t.getBoundingClientRect()]);
 const errors=[];
 for(const [i,[s,a]] of boxes.entries()){
   if(a.left<0||a.right>1600||a.top<0||a.bottom>760)errors.push(s);
   for(const [t,b] of boxes.slice(i+1))
     if(a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top)errors.push([s,t]);
 }
 return errors;
})()"""


def render(ws, name, svg, height):
    def call(method, **params):
        ws.send(json.dumps(dict(id=1, method=method, params=params)))
        while True:
            msg = json.loads(ws.recv(timeout=15))
            if msg.get("id") == 1:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    call("Emulation.setDeviceMetricsOverride", width=1600, height=height, deviceScaleFactor=2, mobile=False)
    frame = call("Page.getFrameTree")["frameTree"]["frame"]["id"]
    call("Page.setDocumentContent", frameId=frame, html='<!doctype html><body style="margin:0;overflow:hidden">'+svg)
    errors = call("Runtime.evaluate", expression=CHECK.replace("760", str(height)), awaitPromise=True, returnByValue=True)["result"]["value"]
    if errors:
        raise ValueError((name, errors))
    png = base64.b64decode(call("Page.captureScreenshot", format="png")["data"])
    size = struct.unpack(">II", png[16:24])
    assert png.startswith(b"\x89PNG") and size == (3200, height*2)
    path = OUT / f"fig06_{name}.png"
    path.write_bytes(png)
    print(path.name, size, path.stat().st_size, "bytes, text bounds PASS")


def main():
    chrome = shutil.which("chrome") or os.path.join(os.environ["ProgramFiles"], "Google/Chrome/Application/chrome.exe")
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        proc = subprocess.Popen([chrome, "--headless=new", "--force-device-scale-factor=2",
            "--remote-debugging-port=0", "--disable-background-networking", "--no-first-run",
            "--disable-sync", "--host-resolver-rules=MAP * ~NOTFOUND", "--user-data-dir="+tmp,
            "about:blank"], stderr=subprocess.DEVNULL)
        try:
            marker = Path(tmp)/"DevToolsActivePort"
            for _ in range(100):
                if marker.exists():
                    break
                time.sleep(.1)
            port = marker.read_text().splitlines()[0]
            with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
                tab = next(t for t in json.load(response) if t["type"] == "page")
            with connect(tab["webSocketDebuggerUrl"], max_size=None) as ws:
                render(ws, "cross_domain_comparison", cross_domain(), 760)
                render(ws, "time_comparison", timing(), 720)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
