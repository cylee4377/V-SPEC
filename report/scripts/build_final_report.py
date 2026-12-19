"""Build the self-contained V-SPEC report with local Chromium, without modifying inputs."""
import base64
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.request import urlopen

from PIL import Image
from pypdf import PdfReader
from websockets.sync.client import connect

REPORT = Path(__file__).resolve().parents[1]
WEB = REPORT.parent / "public"
DIST = REPORT / "dist"
NAME = "V-SPEC_최종_결과보고서"
CH = [next((REPORT/"chapters").glob(f"ch{i:02}_*.md")).read_text(encoding="utf-8-sig").splitlines()
      for i in range(9)]
LOGO = re.search(r'<svg class="brand-logo".*?</svg>', (WEB/"index.html").read_text(encoding="utf8"), re.S)[0]


def image(path, alt):
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img alt="{escape(alt)}" src="data:image/{path.suffix[1:]};base64,{data}">'


def inline(text):
    tokens = []
    def token(html):
        tokens.append(html)
        return f"\x01{len(tokens)-1}\x02"

    def url(m):
        address = m[0].rstrip(".,;")
        return token(f'<a href="{escape(address)}">{escape(address)}</a>') + m[0][len(address):]

    def links(s):
        return re.sub(r"https?://[A-Za-z0-9_./#?=&%~:+-]+", url, s)

    def code(m):
        v = m[1]
        return token("<code>"+(links(v) if v.startswith("http") else escape(v))+"</code>")

    text = re.sub(r"\x60([^\x60]+)\x60", code, text.replace(r"\|", "|"))
    text = re.sub(r"<br\s*/?>", lambda _: token("<br>"), links(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escape(text))
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    for i in reversed(range(len(tokens))):
        text = text.replace(f"\x01{i}\x02", tokens[i])
    return text


def table(rows, chapter, number):
    cells = [[s.strip() for s in re.split(r"(?<!\\)\|", line.strip()[1:-1])] for line in rows]
    n = len(cells[0])
    assert all(len(r) == n for r in cells), (chapter, number, [len(r) for r in cells])
    widths = {2:[22,78], 3:[21,38,41], 4:[16,24,29,31], 5:[14,23,20,16,27],
              6:[5,11,14,24,23,23], 7:[15,8,14,13,15,11,24]}[n]
    widths = {(0,1):[22,78] if n==2 else [18,59,23], (2,2):[7,26,22,12,33], (3,1):[15,43,42],
              (4,3):[10,21,37,32], (5,1):[7,21,34,38], (5,2):[10,28,14,14,34],
              (8,1):[7,21,17,16,39], (8,2):[16,9,27,11,27,10],
              (8,3):[23,43,34]}.get((chapter, number), widths)
    assert len(widths) == n
    cols = "".join(f'<col style="width:{v}%">' for v in widths)
    def row(values, tag):
        return "<tr>"+"".join(f"<{tag}>{inline(v)}</{tag}>" for v in values)+"</tr>"
    body = "".join(row(r, "td") for r in cells[2:])
    return (f'<table class="cols{n} t{chapter}-{number}"><colgroup>{cols}</colgroup>'
            f'<thead>{row(cells[0],"th")}</thead><tbody>{body}</tbody></table>')


def blocks(lines, ch):
    out = []
    i = count = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line == "---":
            continue
        if line.startswith("|"):
            start = i-1
            while i < len(lines) and lines[i].startswith("|"):
                i += 1
            count += 1
            out.append(table(lines[start:i], ch, count))
        elif line.startswith("\x60"*3):
            code = []
            while lines[i].strip() != "\x60"*3:
                s = lines[i]
                style = ("del" if s.startswith("-") else "ins" if s.startswith("+") else "") if line.endswith("diff") else ""
                code.append(f'<span class="{style}">{escape(s)}</span>')
                i += 1
            i += 1
            out.append("<pre>"+"\n".join(code)+"</pre>")
        elif line.startswith("!["):
            alt, name = re.fullmatch(r"!\[(.*)\]\(\.\./assets/(fig0[56]_\w+\.png)\)", line).groups()
            while not lines[i].strip():
                i += 1
            assert lines[i].startswith("> **[그림")
            out.append(f'<figure class="report-figure" data-name="{name}">'+image(REPORT/"assets"/name, alt)
                       +f'<figcaption>{inline(lines[i][2:])}</figcaption></figure>')
            i += 1
        elif match := re.match(r"(#{1,4}) (.*)", line):
            h = len(match[1])
            label = f'<small>CHAPTER {ch:02}</small>' if h == 1 else ""
            out.append(f"<h{h}>{label}{inline(match[2])}</h{h}>")
        elif line.startswith(">"):
            out.append("<blockquote>"+inline(line[1:].strip())+"</blockquote>")
        elif match := re.match(r"- \[([x ])\] (.*)", line):
            out.append(f'<p class="check {"done" if match[1]=="x" else ""}">{inline(match[2])}</p>')
        elif line.startswith("- "):
            sub = "sub" if lines[i-1].startswith(" ") else ""
            out.append(f'<p class="bullet {sub}">{inline(line[2:])}</p>')
        else:
            out.append("<p>"+inline(line)+"</p>")
    return out


CSS = """
@page{size:A4;margin:0}@page :first{margin:0}
*{box-sizing:border-box}
body{margin:0;background:#e5e7eb;color:#101114;font:9.6pt/1.66 "Pretendard Variable",Pretendard,"Malgun Gothic","Segoe UI",sans-serif;
 -webkit-print-color-adjust:exact;print-color-adjust:exact;word-break:keep-all;overflow-wrap:anywhere}
.sheet{background:white;margin:20px auto;width:210mm;height:296.8mm;padding:0 13mm;position:relative;break-before:page}
.sheet:first-child{break-before:auto}
@media print{body{background:white}.sheet{margin:0}}
header,footer,.brand,.mast{display:flex;align-items:center;justify-content:space-between}
header,footer{height:13mm;font-size:8pt;color:#525866}
header{border-bottom:1px solid #e5e7eb;margin-bottom:5mm}
.brand{gap:8px;color:#101114;font-weight:700;letter-spacing:-.02em}
header svg{width:23px;height:23px}
footer{position:absolute;bottom:0;left:13mm;right:13mm;border-top:1px solid #e5e7eb}
footer b,small,a,figcaption strong:first-child{color:#0055ff}
a{text-decoration:none;word-break:break-all}
main{display:flow-root;height:260mm}
h1,h2,h3,h4{break-after:avoid;line-height:1.4;letter-spacing:-.035em}
h1{font-size:17pt;margin:0 0 18px}
small{display:block;font:700 11px "Segoe UI",sans-serif;letter-spacing:.13em;margin-bottom:6px}
main h1:after{content:"";display:block;width:48px;background:#0055ff;height:3px;margin-top:12px}
h2{font-size:13pt;margin:17px 0 9px}
h3{font-size:11pt;color:#174584;margin:15px 0 7px}
h4{font-size:10pt;margin:12px 0 6px}
main>:first-child{margin-top:0}
p{margin:0 0 7px}
code,pre{font-family:"Pretendard Variable",Pretendard,"Malgun Gothic",Consolas,monospace;font-size:.94em}
code{color:#163e77;background:#f4f7fb;border-radius:3px}
em{font-style:normal;color:#525866}
pre,blockquote{background:#f5f7fa;padding:10px 14px;white-space:pre-wrap;margin:10px 0;break-inside:avoid}
pre{font-size:8.5pt;line-height:1.52;word-break:normal}
.del{background:#fef2f2;color:#b91c1c}.ins{background:#ecfdf5;color:#047857}
blockquote{border-left:3px solid #3285ff;font-size:9pt}
.bullet,.check{padding-left:19px;position:relative}.sub{margin-left:18px}
.bullet:before,.check:before{content:"";position:absolute;left:3px;top:9px;width:5px;height:5px;background:#3285ff;border-radius:50%}
.check:before{width:11px;height:11px;top:4px;left:0;background:white;border:1px solid #d97706;border-radius:3px}
.done:before{background:#059669;border-color:#059669}
.done:after{content:"";position:absolute;left:4px;top:6px;width:4px;height:7px;border:solid white;border-width:0 2px 2px 0;transform:rotate(45deg)}
table{table-layout:fixed;border-collapse:collapse;width:100%;font-size:8.35pt;line-height:1.46;margin:9px 0 12px;
 border-top:2px solid #0055ff;word-break:normal;overflow-wrap:anywhere}
thead{display:table-header-group;background:#f4f7fb;color:#173962}
tr{break-inside:avoid}tbody tr:nth-child(even){background:#fafbfd}
td,th{text-align:left;padding:5px 6px;border-bottom:1px solid #e5e7eb;vertical-align:top}
.cols5,.cols6,.cols7{font-size:7.95pt}
:is(.cols5,.cols6,.cols7) :is(td,th){padding:4px}
table code{font-size:1em}
.t8-2 td:nth-child(5){word-break:break-all;font-size:7.6pt}
.report-figure{margin:12px 0 15px;break-inside:avoid;padding:6px;border:1px solid #e5e7eb;border-radius:9px}
figure img{display:block;width:100%;max-height:112mm;object-fit:contain}
figure[data-name*="web_"] img{max-height:91mm}
figcaption{font-size:8.5pt;line-height:1.55;color:#525866;padding:8px;border-top:1px solid #e5e7eb}
.cover{border-top:4px solid #0055ff;padding-top:54px}
.mast .brand{font:800 26px "Segoe UI",sans-serif}
.mast svg{width:44px;height:44px}
.pill,.tags span{background:#eff6ff;color:#0055ff;padding:7px 13px;border-radius:30px;font-size:9pt;font-weight:700}
.hero{margin-right:-34px;height:475px;display:flex;align-items:center;position:relative}
.hero h1{font-size:24pt;line-height:1.48;width:395px;letter-spacing:-.055em}
.hero h1 span{display:block;color:#0055ff;font:800 50px "Segoe UI",sans-serif;margin-bottom:15px}
.hero img{position:absolute;right:0;width:345px;height:440px;object-fit:contain;background:radial-gradient(ellipse,#eff6ff 25%,transparent 70%)}
.tags{display:flex;gap:7px}.tags span{padding:5px 10px;font-size:8pt}
.cover table{font-size:9pt;line-height:1.55}.cover td,.cover th{padding:10px}
.toc{display:grid;grid-template-columns:1fr 1fr;gap:7px 12px;margin:10px 0 20px}
.toc a{display:flex;gap:10px;align-items:center;color:#101114;border:1px solid #e5e7eb;border-radius:7px;padding:7px;font-size:9pt}
.toc b{background:#eff6ff;color:#0055ff;border-radius:5px;padding:2px 7px}
.summary h2{border-left:4px solid #0055ff;padding-left:10px}
.summary p{font-size:9.6pt}.summary table{font-size:8.3pt;line-height:1.52}
.summary td{padding:7px 6px}
"""

def document():
    cover = CH[0]
    toc = next(i for i, s in enumerate(cover) if s.startswith("## 목차"))
    summary = next(i for i, s in enumerate(cover) if s.startswith("## 핵심"))
    first = blocks(cover[:toc], 0)
    title = cover[0][2:].replace("V-SPEC:", "<span>V-SPEC:</span>").replace(" 자동 검토", "<br>자동 검토")
    links = "".join(f'<a href="#ch{i}"><b>{i:02}</b>{inline(v.split(". ",1)[1])}</a>'
                    for i, v in enumerate((v for v in cover[toc:summary] if re.match(r"\d+\. ", v)), 1))
    pages = [f'''<section class="sheet cover"><div class="mast"><div class="brand">{LOGO}V-SPEC</div>
        <div class="pill">{inline(cover[2])}</div></div>
        <div class="hero"><div><h1>{title}</h1><div class="tags"><span>모순 검출</span><span>변경 분석</span>
        <span>V-모델 사양서 · RTM</span></div></div>{image(WEB/"assets/ecu_full.webp","ECU")}</div>
        {first[-1]}</section>''']
    pages.append(f'<article class="summary"><h2>{cover[toc][3:]}</h2><div class="toc">{links}</div>'
                 + "".join(blocks(cover[summary:], 0)).replace("t0-1", "t0-2") + "</article>")
    for i, lines in enumerate(CH[1:], 1):
        pages.append(f'<article id="ch{i}">'+"".join(blocks(lines, i))+"</article>")
    return (f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>{NAME}</title><style>{CSS}</style><body>'
            + "".join(pages) + f'''<template><section class="sheet"><header>
            <div class="brand">{LOGO}V-SPEC 최종 결과보고서</div>2026학년도 인공지능이해 기말 프로젝트</header>
            <main></main><footer>전기공학전공 · 2022046935 · 이충연
            <div>Page <b class="pageNumber"></b> / <span class="totalPages"></span></div></footer>
            </section></template></body></html>''')


PAGINATE = r"""(async()=>{
 await Promise.all([...document.images].map(i=>i.decode()));
 await document.fonts.ready;
 const tpl=document.querySelector('template');
 for (const article of document.querySelectorAll('article')) {
   let main;
   function page(){
     let sheet=tpl.content.firstElementChild.cloneNode(true);
     if(!main)sheet.id=article.id;
     sheet.dataset.chapter=article.id;
     sheet.classList.add(...article.classList);
     document.body.append(sheet);
     main=sheet.querySelector('main');
   }
   page();
   function fits(){return main.scrollHeight<=main.clientHeight+1}
   let pending=[];
   for(const node of [...article.children]){
     if (/^H[1-4]$/.test(node.tagName)){pending.push(node);continue}
     const table=node.tagName==='TABLE';
     const rows=table?[...node.tBodies[0].rows]:[];
     if(table)node.tBodies[0].replaceChildren(rows.shift());
     if(pending.some(h=>/^((1\.3|2\.4|5\.6) )/.test(h.textContent)) && main.childElementCount)page();
     const existing=main.childElementCount;
     main.append(...pending,node);
     if(!fits() && existing){page();main.append(...pending,node)}
     pending=[];
     if(!fits())throw Error('Oversize '+node.innerText.slice(0,50));
     let current=node;
     for(const row of rows){
       current.tBodies[0].append(row);
       if(!fits()){
         row.remove();
         page();
         current=node.cloneNode(true);
         current.tBodies[0].replaceChildren(row);
         main.append(current);
         if(!fits())throw Error('oversize row');
       }
     }
   }
   if(pending.length)throw Error('orphan');
   article.remove();
 }
 tpl.remove();
 let sheets=[...document.querySelectorAll('.sheet')];
 sheets.slice(1).forEach((s,i)=>{
   s.querySelector('.pageNumber').textContent=i+2;
   s.querySelector('.totalPages').textContent=sheets.length;
 });
 return sheets.map((s,i)=>[i+1,s.dataset.chapter||'cover',Math.round(s.querySelector('main')?.lastElementChild.getBoundingClientRect().bottom-s.getBoundingClientRect().top)||0])
})()"""


def build(ws):
    def call(method, **params):
        ws.send(json.dumps(dict(id=1, method=method, params=params)))
        while True:
            msg = json.loads(ws.recv(timeout=45))
            if msg.get("id")==1:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def js(expression):
        response = call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in response:
            raise ValueError(response["result"].get("description",response["exceptionDetails"]))
        return response["result"]["value"]

    call("Emulation.setDeviceMetricsOverride", width=900, height=1200, deviceScaleFactor=2, mobile=False)
    frame = call("Page.getFrameTree")["frameTree"]["frame"]["id"]
    call("Page.setDocumentContent", frameId=frame, html=document())
    layout = js(PAGINATE)
    print(layout)
    html = "<!doctype html>"+js("document.documentElement.outerHTML")
    (DIST/(NAME+".html")).write_text(html, encoding="utf8")
    images = js("[...document.images].filter(i=>i.complete && i.naturalWidth>0 && i.src.startsWith('data:')).length")
    overflow = js("""[...document.querySelectorAll('body,.sheet,main,td,th,pre,p,h1,h2,h3,h4,figure,figcaption,.hero')]
      .filter(n=>n.scrollWidth>n.clientWidth||n.scrollHeight>n.clientHeight+1)
      .map(n=>[n.tagName,n.innerText.slice(0,25),n.scrollWidth-n.clientWidth,n.scrollHeight-n.clientHeight])""")
    print('images', images, 'overflow', overflow[:10])
    assert images == 10 and not overflow
    pdf = base64.b64decode(call("Page.printToPDF", printBackground=True, preferCSSPageSize=True,
        displayHeaderFooter=False, marginTop=0, marginBottom=0, marginLeft=0, marginRight=0,
        paperWidth=210/25.4, paperHeight=297/25.4)["data"])
    (DIST/(NAME+".pdf")).write_bytes(pdf)
    print("sizes", len(html.encode()),len(pdf))
    for name, selector in [("01_cover",".cover"),("02_toc_summary",".summary"),
                           ("03_ch5_plots","[data-name*=ablation]"),("04_ch6_results","[data-name*=cross_domain]"),
                           ("05_ch7_prompts",".t7-2:has(tbody tr:nth-child(3))"),("06_ch8_refs",".t8-2")]:
        clip=js(f"""(()=>{{const r=document.querySelector('{selector}').closest('.sheet').getBoundingClientRect();
            return {{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}}}})()""")
        png=base64.b64decode(call("Page.captureScreenshot", format="png", clip=clip, captureBeyondViewport=True)["data"])
        (DIST/"_preview"/(name+".png")).write_bytes(png)
        with Image.open(BytesIO(png)) as im:
            print(name, im.size, len(png))
            im.verify()
    reader=PdfReader(BytesIO(pdf))
    texts=[re.sub(r"\s+","",page.extract_text()) for page in reader.pages]
    print("pages",len(texts),"lengths",list(map(len,texts)))
    checks=[re.sub(r"\s+","",lines[0][2:]) for lines in CH]+["SRS_Wdg_12106","16.67%","100.0%","4.70분","56b0d0e","ae3b295ded5b"]
    missing=[s for s in checks if s not in "".join(texts)]
    hashes=set(re.findall(r"[a-f0-9]{64}", "\n".join(CH[8])))
    print("missing",missing, "SHA-256",len(hashes))
    assert len(hashes)==6 and all(h in "".join(texts) for h in hashes)
    assert len(layout)==len(texts) and not missing and all(len(s)>80 for s in texts)
    assert all(f"Page{i}/{len(texts)}" in s for i,s in enumerate(texts[1:],2))


def main():
    (DIST/"_preview").mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        proc=subprocess.Popen([r"C:\Program Files\Google\Chrome\Application\chrome.exe","--headless=new",
            "--remote-debugging-port=0","--disable-background-networking","--no-first-run","--disable-sync",
            "--host-resolver-rules=MAP * ~NOTFOUND","--user-data-dir="+tmp,"about:blank"],stderr=subprocess.DEVNULL)
        try:
            marker=Path(tmp)/"DevToolsActivePort"
            for _ in range(120):
                if marker.exists():
                    break
                time.sleep(.1)
            port=marker.read_text().splitlines()[0]
            with urlopen(f"http://127.0.0.1:{port}/json/list",timeout=5) as response:
                tab=next(t for t in json.load(response) if t["type"]=="page")
            with connect(tab["webSocketDebuggerUrl"],max_size=None) as ws:
                build(ws)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__=="__main__":
    main()
