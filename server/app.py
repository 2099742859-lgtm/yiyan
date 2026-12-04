"""
一言 API · Yiyan API
===================
把 11,288 条中文句子包装成 HTTP 接口，兼容 hitokoto v1 的常用参数。
单进程内存索引：启动时加载一次，之后每次请求都是 O(log n)。
"""

from __future__ import annotations

import bisect
import json
import os
import random
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

# ── 数据加载 ──────────────────────────────────────────────
HERE = Path(__file__).resolve().parent
CANDIDATES = [
    HERE / "data" / "all.json",
    HERE.parent / "data" / "all.json",
]
DATA_PATH = next((p for p in CANDIDATES if p.exists()), None)
if DATA_PATH is None:
    raise RuntimeError("找不到 data/all.json，请在仓库根目录或 server/ 目录下运行")

CAT_NAMES = {
    "a": "动画", "b": "漫画", "c": "游戏", "d": "文学",
    "e": "原创", "f": "网络", "g": "其他", "h": "影视",
    "i": "诗词", "j": "网易云", "k": "哲学", "l": "抖机灵",
}

RAW: list[list[str]] = json.loads(DATA_PATH.read_text(encoding="utf-8"))

ITEMS: list[dict] = []
for i, row in enumerate(RAW, start=1):
    text, frm, who, cat = (row + ["", "", "a"])[:4] if len(row) < 4 else row
    ITEMS.append({
        "id": i,
        "hitokoto": text,
        "type": cat,
        "from": frm or "",
        "from_who": who or None,
        "length": len(text),
    })

# 分类 → 按长度排序的条目与长度数组（配合 bisect 做长度区间筛选）
BY_CAT: dict[str, tuple[list[dict], list[int]]] = {}
for cat in CAT_NAMES:
    bucket = sorted((it for it in ITEMS if it["type"] == cat), key=lambda x: x["length"])
    BY_CAT[cat] = (bucket, [it["length"] for it in bucket])

ALL_KEYS = list(CAT_NAMES.keys())
MAX_LEN = max(it["length"] for it in ITEMS)
MIN_LEN = min(it["length"] for it in ITEMS)

# ── 应用 ─────────────────────────────────────────────────
app = FastAPI(
    title="一言 API",
    version="1.0.0",
    description="11,288 条中文句子，12 个分类。无限速、无鉴权、支持 CORS。",
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
    max_age=86400,
)


def parse_cats(raw: str | None) -> list[str]:
    """c=a|c  或 c=a,c  或 c=all / 空 → 全部分类"""
    if not raw or raw.strip().lower() in {"all", "*"}:
        return ALL_KEYS
    keys = [k.strip().lower() for k in raw.replace(",", "|").split("|") if k.strip()]
    valid = [k for k in keys if k in CAT_NAMES]
    return valid or ALL_KEYS


def pick_one(cats: list[str], mn: int, mx: int) -> dict | None:
    ranges: list[tuple[list[dict], int, int]] = []
    total = 0
    for c in cats:
        bucket, lens = BY_CAT[c]
        lo = bisect.bisect_left(lens, mn)
        hi = bisect.bisect_right(lens, mx)
        if hi > lo:
            ranges.append((bucket, lo, hi))
            total += hi - lo
    if not total:
        return None
    r = random.randrange(total)
    for bucket, lo, hi in ranges:
        n = hi - lo
        if r < n:
            return bucket[lo + r]
        r -= n
    return None


def public(item: dict) -> dict:
    return {
        "id": item["id"],
        "hitokoto": item["hitokoto"],
        "type": item["type"],
        "from": item["from"],
        "from_who": item["from_who"],
        "length": item["length"],
    }


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return HTMLResponse(DOCS_HTML)


@app.get("/hitokoto", summary="取一条（或一批）一言")
@app.get("/api/hitokoto", include_in_schema=False)
def hitokoto(
    c: str | None = Query(None, description="分类：a–l，多个用 | 或 , 分隔，all 为全部"),
    encode: str = Query("json", description="返回格式：json / text / js"),
    callback: str | None = Query(None, description="encode=js 时的回调函数名"),
    min_length: int = Query(0, ge=0, description="最短字数"),
    max_length: int = Query(0, ge=0, description="最长字数，0 表示不限"),
    n: int = Query(1, ge=1, le=50, description="一次返回几条（1–50）"),
):
    cats = parse_cats(c)
    mn = max(0, min_length)
    mx = max_length if max_length and max_length >= mn else MAX_LEN

    items = []
    for _ in range(n):
        it = pick_one(cats, mn, mx)
        if it is None:
            break
        items.append(public(it))

    if not items:
        return JSONResponse(
            {"error": "no match", "message": f"没有长度在 {mn}–{mx} 之间、分类为 {','.join(cats)} 的句子"},
            status_code=404,
        )

    payload = items[0] if n == 1 else items

    headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

    if encode == "text":
        body = items[0]["hitokoto"]
        if items[0]["from"]:
            body += f" ——《{items[0]['from']}》"
        return PlainTextResponse(body, headers=headers)

    if encode == "js":
        cb = callback or "hitokoto"
        safe = "".join(ch for ch in cb if ch.isalnum() or ch in "_$.") or "hitokoto"
        body = f"{safe}({json.dumps(payload, ensure_ascii=False)})"
        return PlainTextResponse(body, media_type="application/javascript", headers=headers)

    return JSONResponse(payload, headers=headers)


@app.get("/categories", summary="分类与条数")
def categories():
    return {
        "total": len(ITEMS),
        "categories": [
            {"key": k, "name": CAT_NAMES[k], "count": len(BY_CAT[k][0])}
            for k in ALL_KEYS
        ],
    }


@app.get("/stats", summary="数据统计")
def stats():
    return {
        "total": len(ITEMS),
        "categories": len(CAT_NAMES),
        "avg_length": round(sum(it["length"] for it in ITEMS) / len(ITEMS), 1),
        "min_length": MIN_LEN,
        "max_length": MAX_LEN,
        "source": "hitokoto-osc/sentences-bundle",
    }


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok", "items": len(ITEMS)}


# ── 说明页 ───────────────────────────────────────────────
DOCS_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>一言 API</title>
<style>
:root{--bg:#0a0b0d;--ink:#e9e4d9;--dim:#b3ada0;--faint:#7d7869;--acc:#c9a227;--line:rgba(233,228,217,.1);
--serif:"Noto Serif SC","Songti SC",serif;--mono:ui-monospace,SFMono-Regular,Menlo,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.7 system-ui,-apple-system,"PingFang SC",sans-serif;
background-image:radial-gradient(70vw 40vw at 10% -10%,rgba(201,162,39,.12),transparent 60%)}
main{max-width:880px;margin:0 auto;padding:56px 22px 80px}
h1{font-family:var(--serif);font-weight:400;font-size:34px;letter-spacing:.06em;margin:0 0 6px}
.sub{color:var(--faint);font-family:var(--mono);font-size:11px;letter-spacing:.28em;text-transform:uppercase;margin-bottom:34px}
h2{font-family:var(--serif);font-weight:400;font-size:19px;letter-spacing:.05em;margin:44px 0 14px;padding-top:22px;border-top:1px solid var(--line)}
code{font-family:var(--mono);font-size:12.5px;background:rgba(255,255,255,.06);padding:2px 6px;border-radius:5px}
pre{background:#101216;border:1px solid var(--line);border-radius:12px;padding:16px 18px;overflow:auto;font-family:var(--mono);font-size:12.5px;line-height:1.75;color:#d8d3c7}
table{width:100%;border-collapse:collapse;font-size:14px;margin:10px 0 4px}
th,td{text-align:left;padding:9px 6px;border-bottom:1px solid var(--line);vertical-align:top;color:var(--dim)}
th{color:var(--ink);font-weight:500;font-size:13px}
td:first-child{width:130px;color:var(--acc);font-family:var(--mono);font-size:12.5px}
.demo{border:1px solid var(--line);border-radius:14px;padding:22px;background:rgba(255,255,255,.02)}
#q{font-family:var(--serif);font-size:24px;line-height:1.7;min-height:44px;margin:0 0 10px}
#meta{color:var(--faint);font-size:13px;margin:0 0 16px}
#j{font-family:var(--mono);font-size:12px;color:var(--dim);white-space:pre-wrap;word-break:break-all;margin-top:14px}
button{background:var(--acc);color:#0a0b0d;border:0;border-radius:999px;padding:9px 18px;font-size:13px;cursor:pointer}
button.ghost{background:transparent;color:var(--dim);border:1px solid var(--line);margin-left:8px}
a{color:var(--acc)}
footer{margin-top:50px;padding-top:20px;border-top:1px solid var(--line);color:var(--faint);font-size:12px;font-family:var(--mono)}
</style></head><body><main>
<h1>一言 API</h1>
<div class="sub">11,288 sentences · 12 categories · no rate limit</div>

<div class="demo">
  <p id="q">点击按钮试一下</p>
  <p id="meta"></p>
  <button onclick="tryIt()">GET /hitokoto</button>
  <button class="ghost" onclick="tryIt('d')">只要文学</button>
  <button class="ghost" onclick="tryIt('i',40,10)">诗词 · 短句</button>
  <div id="j"></div>
</div>

<h2>端点</h2>
<table>
<tr><th>路径</th><th>说明</th></tr>
<tr><td>GET /hitokoto</td><td>随机取一条（或一批），支持分类、长度、格式参数</td></tr>
<tr><td>GET /categories</td><td>12 个分类及各自条数</td></tr>
<tr><td>GET /stats</td><td>总数、平均字数、长短极值</td></tr>
<tr><td>GET /docs</td><td>自动生成的 OpenAPI 交互文档</td></tr>
</table>

<h2>参数</h2>
<table>
<tr><th>参数</th><th>说明</th></tr>
<tr><td>c</td><td>分类 <code>a</code>–<code>l</code>，多个用 <code>|</code> 或 <code>,</code> 分隔；<code>all</code> 或不传为全部。a 动画 / b 漫画 / c 游戏 / d 文学 / e 原创 / f 网络 / g 其他 / h 影视 / i 诗词 / j 网易云 / k 哲学 / l 抖机灵</td></tr>
<tr><td>encode</td><td><code>json</code>（默认）、<code>text</code> 纯文本、<code>js</code> JSONP</td></tr>
<tr><td>callback</td><td><code>encode=js</code> 时的回调名，默认 <code>hitokoto</code></td></tr>
<tr><td>min_length / max_length</td><td>按字数过滤，闭区间；<code>max_length=0</code> 表示不限</td></tr>
<tr><td>n</td><td>一次返回几条，1–50，默认 1（&gt;1 时返回数组）</td></tr>
</table>

<h2>调用示例</h2>
<pre>curl "https://HOST/hitokoto?c=d"
curl "https://HOST/hitokoto?c=a|c&amp;encode=text"
curl "https://HOST/hitokoto?c=i&amp;min_length=8&amp;max_length=20&amp;n=5"</pre>

<pre>fetch("https://HOST/hitokoto?c=d")
  .then(r =&gt; r.json())
  .then(d =&gt; console.log(d.hitokoto, "——", d.from));</pre>

<pre>&lt;script src="https://HOST/hitokoto?encode=js&amp;callback=cb"&gt;&lt;/script&gt;
&lt;script&gt;function cb(d){ console.log(d.hitokoto) }&lt;/script&gt;</pre>

<h2>响应</h2>
<pre>{
  "id": 8842,
  "hitokoto": "人生如逆旅，我亦是行人。",
  "type": "i",
  "from": "临江仙·送钱穆父",
  "from_who": "苏轼",
  "length": 12
}</pre>

<footer>数据 <a href="https://github.com/hitokoto-osc/sentences-bundle">hitokoto-osc/sentences-bundle</a> · AGPL-3.0 · 无限速、无鉴权</footer>
</main>
<script>
async function tryIt(c, maxLen, minLen){
  let u = "/hitokoto";
  const p = new URLSearchParams();
  if (c) p.set("c", c);
  if (maxLen) p.set("max_length", maxLen);
  if (minLen) p.set("min_length", minLen);
  if ([...p].length) u += "?" + p;
  const r = await fetch(u);
  const d = await r.json();
  document.getElementById("q").textContent = d.hitokoto;
  document.getElementById("meta").textContent =
    (d.from ? "——《" + d.from + "》" : "") + (d.from_who ? " · " + d.from_who : "") +
    "　[" + d.type + " · " + d.length + " 字 · id " + d.id + "]";
  document.getElementById("j").textContent = JSON.stringify(d, null, 2);
}
tryIt();
</script>
</body></html>"""
