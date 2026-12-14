# -*- coding: utf-8 -*-
"""code_shots.py ｜ 把关键代码段渲染成带高亮与作者标识的截图（题目要求：代码须截图并带个性化标识）｜张三 20230001"""
import asyncio
import os
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer
from playwright.async_api import async_playwright

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(BASE, "06_过程", "截图")
# (文件, 锚点文本, 锚点后行数, 名称)：按锚点定位，避免行号写错
SEGS = [
    ("dq_engine.py", "# -*- coding", 40, "代码1_巡检引擎_文件头与配置"),
    ("dq_engine.py", '@rule("S01"', 16, "代码2_金额勾稽规则S01"),
    ("hand_ledger.py", "        # ---- 金额异常", 22, "代码3_手算台账逐行判定"),
    ("reconcile.py", "RULE2CAT = {", 24, "代码4_规则到六类的对账映射"),
    ("dq_engine.py", "    # ---- 质量分", 18, "代码5_质量分计算"),
]


def html(code, title):
    fmt = HtmlFormatter(style="friendly", linenos="table", nowrap=False)
    body = highlight(code, PythonLexer(), fmt)
    css = fmt.get_style_defs(".highlight")
    return f"""<html><head><meta charset="utf-8"><style>
{css}
body{{margin:0;background:#fff;font-family:"DejaVu Sans Mono",monospace}}
.hd{{background:#12212f;color:#fff;padding:10px 16px;font-family:"Noto Sans CJK SC",sans-serif;font-size:15px}}
.hd b{{color:#7fd1d3}} .hd span{{color:#9fb4c7;font-size:12px;margin-left:12px}}
.bd{{padding:6px 12px 14px}} .highlight{{font-size:12.5px;line-height:1.5}}
td.linenos{{color:#9aa5b1;padding-right:10px}} pre{{margin:0}}
</style></head><body><div class="hd"><b>{title}</b><span>作者：张三（学号 20230001）· 23级大数据（数据管理方向）班 · 期末大作业 题目A</span></div>
<div class="bd">{body}</div></body></html>"""


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1400, "height": 900}, device_scale_factor=2)
        pg = await ctx.new_page()
        for fn, anchor, n, name in SEGS:
            lines = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), fn), encoding="utf-8").read().split("\n")
            a = next((i for i, ln in enumerate(lines) if ln.startswith(anchor)), 0)
            z = min(a + n, len(lines))
            code = "\n".join(lines[a:z])
            h = html(code, f"{fn}　第 {a + 1}–{z} 行")
            tmp = os.path.join("/tmp", name + ".html")
            open(tmp, "w", encoding="utf-8").write(h)
            await pg.goto("file://" + tmp)
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=os.path.join(OUT, name + ".png"), full_page=True)
            print("shot", name)
        await b.close()

asyncio.run(main())
