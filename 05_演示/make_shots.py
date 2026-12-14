# -*- coding: utf-8 -*-
"""make_shots.py ｜ 用无头浏览器截取工具页面（供报告插图与演示视频使用）｜张三 20230001"""
import asyncio, os
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8011"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "06_过程", "截图")
PAGES = [("login", "/login", "01_登录页"), ("dashboard", "/dashboard", "02_巡检总览"),
         ("catalog", "/catalog", "03_资产目录"), ("table", "/table/orders", "04_订单表详情"),
         ("rules", "/rules", "05_质量规则"), ("issues", "/issues", "06_问题台账"),
         ("dict", "/dictionary", "07_数据字典"), ("lineage", "/lineage", "08_血缘关系"),
         ("diff", "/diff", "09_v1v2差异"), ("rec", "/reconcile", "10_人工对账")]

async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        pg = await ctx.new_page()
        for key, path, name in PAGES:
            if key == "login":
                await pg.goto(BASE + "/login")
            else:
                await pg.goto(BASE + "/login")
                await pg.fill("input[name=username]", "20230001")
                await pg.fill("input[name=password]", "dq2026")
                await pg.click("button[type=submit]")
                await pg.wait_for_load_state("networkidle")
                await pg.goto(BASE + path)
            await pg.wait_for_load_state("networkidle")
            await pg.wait_for_timeout(400)
            await pg.screenshot(path=os.path.join(OUT, f"{name}.png"), full_page=False)
            print("shot", name)
        await b.close()

asyncio.run(main())
