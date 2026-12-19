"""Render chapter 5 charts with local Chrome. HTML and SVG stay in memory."""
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
GREEN, AMBER, RED = "#059669", "#D97706", "#DC2626"
TOP, BASE = 232, 592


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Plot:
    def __init__(self, title, subtitle, maximum=100):
        self.maximum = maximum
        self.parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="760">
        <style>text{font-family:"Pretendard Variable","Pretendard","Malgun Gothic",sans-serif}
        .num{font-family:"JetBrains Mono",Consolas,monospace}</style>
        <rect width="1600" height="760" fill="#FFFFFF"/>''']
        self.text(54, 61, title, 33, INK, 700, "start")
        self.text(55, 105, subtitle, 21, SUB, 400, "start")
        self.line(54, 133, 1546, 133, GRID)
        step = 20 if maximum == 100 else 40
        for tick in range(0, maximum+1, step):
            y = self.y(tick)
            self.line(116, y, 1540, y, GRID if tick else SLATE, 1.3)
            self.text(96, y+7, str(tick)+("%" if maximum == 100 else ""),
                      21, SUB, 400, "end", True)
        self.line(116, TOP, 116, BASE, SLATE)

    def y(self, value):
        return BASE-(BASE-TOP)*value/self.maximum

    def text(self, x, y, value, size=22, color=INK, weight=600, anchor="middle", mono=False):
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                          f'font-size="{size}" font-weight="{weight}" class="{"num" if mono else ""}">'
                          f'{escape(value)}</text>')

    def line(self, x, y, x2, y2, color, width=1, dash="none"):
        self.parts.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{color}" '
                          f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def dot(self, x, y, radius=8):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{BLUE}" stroke="white" stroke-width="3"/>')

    def legend(self, x, label, color):
        self.parts.append(f'<rect x="{x}" y="162" width="18" height="18" rx="3" fill="{color}"/>')
        self.text(x+28, 178, label, 19, SUB, 600, "start")

    def bar(self, x, value, color, label, width=95):
        y = self.y(value)
        self.parts.append(f'<rect x="{x-width/2}" y="{y}" width="{width}" height="{BASE-y}" fill="{color}"/>')
        self.text(x, y-13, label, 21, SUB if color == OLD else color, 700, mono=self.maximum == 100)

    def finish(self, note):
        self.line(54, 687, 1546, 687, GRID)
        self.text(55, 729, note, 18, SUB, 400, "start")
        return "".join(self.parts) + "</svg>"


def ablation():
    a = read("eval/eval_metrics.json")["module_a"]
    assert a["confusion_matrix"] == dict(TP=13, FN=0, FP=0, TN=12)
    p = Plot("EV BMS 모듈 A 5단계 엔지니어링 튜닝(Ablation) 재현율 변화",
             "Zero-Leakage 원칙 유지 · EV BMS 판별기 벤치마크 25쌍(양성 13 · Hard Negative 12), 전 라운드 정밀도 100.0%(FP=0)")
    p.line(120, 171, 168, 171, BLUE, 4)
    p.dot(144, 171)
    p.text(182, 178, "재현율", 20, SUB, 600, "start")
    p.line(310, 171, 365, 171, AMBER, 3, "9 6")
    p.text(380, 178, "목표 기준 85%", 20, AMBER, 600, "start")
    p.line(116, p.y(85), 1540, p.y(85), AMBER, 2.5, "10 7")
    rates = [38.5, 53.9, 61.5, 76.9, 100.0]  # Published round labels in src/eval_charts.py
    hits = [5, 7, 8, 10, 13]
    labels = ["기본 700자 절단", "2,500자 복구", "CoT · 배치 4", "단일 ECU 전제", "2-Tier Neon"]
    for i, rate in enumerate(rates):
        x, y = 232+i*298, p.y(rate)
        if i:
            prev = rates[i-1]
            p.line(x-298, p.y(prev), x, y, BLUE, 5)
            p.text(x-133, (p.y(prev)+y)/2+45, f"+{rate-prev:.1f}%p", 22, GREEN, 700, mono=True)
        p.text(x, y-(53 if i == 3 else 26), f"{rate:.1f}% ({hits[i]}/13)", 25, BLUE, 700, mono=True)
        p.text(x, 630, f"R{i+1}", 23, INK, 700, mono=True)
        p.text(x, 662, f"({labels[i]})", 20, SUB, 500)
    for i, rate in enumerate(rates):
        p.dot(232+i*298, p.y(rate), 10)
    return p.finish("라운드별 재현율과 증감은 기존 차트 표시값 기준 · 괄호 안은 실제 검출 쌍 수 / 양성 쌍 수 · R2의 7/13은 약 53.85%")


def recovery():
    evidence = read("report/evidence_pack.json")["parser_citation_evidence"]
    p = Plot("외부 공식 AUTOSAR PDF 파서 정규식 1줄 보완 전·후 비교",
             "AUTOSAR_SRS_ModeManagement.pdf (R21-11) 제목 내 숫자 문헌 인용([2], [4]) 허용 효과 · 기존 EV BMS 662/662 회귀 일치", 160)
    p.text(116, 178, "요구사항 수 (건)", 20, SUB, 600, "start")
    p.legend(1110, "보완 전", OLD)
    p.legend(1250, "보완 후", BLUE)
    p.legend(1390, "가짜 신규", RED)
    mm = evidence["mode_management_v1"]
    for i, (field, label, detail) in enumerate([
        (None, "ModeManagement 구판(v1) 파싱", "복구"),
        ("added", "1단계 Diff ADDED(신규) 판정", "오탐 제거"),
        ("modified_candidates", "2단계 의미 변경 후보", "정상 대조 편입"),
    ]):
        x = 350 + 478*i
        a, b = [evidence[s][field] if field else mm[s] for s in ("before", "after")]
        assert abs(b-a) == 59
        p.bar(x-66, a, OLD, f"{a}건", 108)
        p.bar(x+66, b, BLUE, f"{b}건", 108)
        if field == "added":
            p.parts.append(f'<rect x="{x-120}" y="{p.y(a)}" width="108" height="{p.y(b)-p.y(a)}" fill="{RED}"/>')
            p.text(x-66, (p.y(a)+p.y(b))/2+7, "59건", 21, "white", 700)
        p.text(x, 631, label, 22, INK, 700)
        p.text(x, 663, f"{b-a:+d}건 {detail}", 21, GREEN if b < a else BLUE, 700)
    return p.finish("출처: data/holdout_external/SOURCES.md 및 report/evidence_pack.json (pypdf 7.2.0 / 7.4.1 대조 검증)")


def holdout():
    runs = [read(f"eval/external_holdout_{s}metrics.json") for s in ("before_", "")]
    p = Plot("외부 AUTOSAR Track 2 (공식 314건 + 평가용 OEM 12건 = 326건) 1줄 일반화 전·후 비교",
             "최대 모델 gemini-4-hydrogen · max_pairs=36 · 동일 외부 세트 재측정(프롬프트·판별기 무변경, RAG 티어 규칙 1줄 일반화)")
    p.legend(116, "일반화 전 (Before)", OLD)
    p.legend(367, "일반화 후 (After)", BLUE)
    for i, (label, key) in enumerate([
        ("판별기 단독 재현율 (12쌍)", "recall"), ("RAG 양성 후보 포함률 (36쌍 한도)", "candidate_recall"),
        ("End-to-End 모순 재현율", "recall"), ("End-to-End 정밀도 (라벨 쌍)", "precision"),
    ]):
        x = 294 + 356*i
        values = []
        for run, shift, color in zip(runs, (-80, 80), (OLD, BLUE)):
            m = run["track2"]["e2e" if i else "classifier"]
            assert m["checked"] == (36 if i else 12)
            value = 100*m[key]
            values.append(value)
            suffix = f"FP={m['fp']}" if i == 3 else f"{round(value*6/100)}/6"
            rate = "100.0" if value == 100 else f"{value:.2f}"
            p.bar(x+shift, value, color, f"{rate}% ({suffix})", 106)
        p.text(x, 630, label, 19, INK, 700)
        delta = values[1]-values[0]
        p.text(x, 663, f"+{delta:.2f}%p" if delta else "변화 없음", 21, GREEN if delta else SLATE, 700)
    before, after = runs[0]["measured_subtotal_krw"], runs[1]["actual_cost_krw"]
    return p.finish(f"누적 평가 비용 약 ₩314(Before 확인 ₩{before:.2f} + 임베딩 추정 ~₩21 + After ₩{after:.2f}, 예산 ₩500 준수) · EV BMS 355건·OBC 29건 회귀 100% 동일")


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


def render(ws, name, svg):
    def call(method, **params):
        ws.send(json.dumps(dict(id=1, method=method, params=params)))
        while True:
            msg = json.loads(ws.recv(timeout=15))
            if msg.get("id") == 1:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    call("Emulation.setDeviceMetricsOverride", width=1600, height=760, deviceScaleFactor=2, mobile=False)
    frame = call("Page.getFrameTree")["frameTree"]["frame"]["id"]
    call("Page.setDocumentContent", frameId=frame, html='<!doctype html><body style="margin:0;overflow:hidden">'+svg)
    errors = call("Runtime.evaluate", expression=CHECK, awaitPromise=True, returnByValue=True)["result"]["value"]
    if errors:
        raise ValueError((name, errors))
    png = base64.b64decode(call("Page.captureScreenshot", format="png")["data"])
    size = struct.unpack(">II", png[16:24])
    assert png.startswith(b"\x89PNG") and size == (3200, 1520)
    path = OUT / f"fig05_{name}.png"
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
                for name, plot in [("bms_ablation_curve", ablation), ("parser_recovery", recovery),
                                   ("autosar_before_after", holdout)]:
                    render(ws, name, plot())
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
