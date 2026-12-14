# -*- coding: utf-8 -*-
"""onepager.py ｜ 一页纸管理层摘要（A4 单页）｜张三 20230001"""
import json
import os
import subprocess

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MID = os.path.join(BASE, "02_分析", "中间结果")
OUT = os.path.join(BASE, "04_报告")

with open(os.path.join(MID, "metrics_all.json"), encoding="utf-8") as f:
    M = json.load(f)
V1, V2, COMP, RISK = M["v1"], M["v2"], M["comparable"], M["risk"]


def n(x, d=0):
    return f"{x:,.{d}f}"


CSS = """
@page { size: A4; margin: 1.4cm 1.5cm; }
body { font-family:"Noto Serif CJK SC",serif; font-size: 9.6pt; line-height:1.5; color:#152231; }
h1 { font-family:"Noto Sans CJK SC"; font-size: 15pt; margin:0 0 2pt; }
.sub { font-family:"Noto Sans CJK SC"; font-size:9.4pt; color:#5b6c7e; margin-bottom:8pt; }
.row { display:flex; gap:8pt; margin-bottom:7pt; }
.kpi { flex:1; border:0.7pt solid #cfd9e2; border-radius:4pt; padding:5pt 7pt; background:#f8fbfd; }
.kpi .l { font-family:"Noto Sans CJK SC"; font-size:7.8pt; color:#5b6c7e; }
.kpi .v { font-family:"Noto Sans CJK SC"; font-size:13pt; font-weight:700; color:#1f4e74; }
.kpi .n { font-size:7.6pt; color:#6b7a8d; }
h2 { font-family:"Noto Sans CJK SC"; font-size:10.2pt; margin:9pt 0 3pt; padding-left:5pt; border-left:2.4pt solid #2f6f9f; }
p { margin:0 0 4pt; text-align:justify; }
table { width:100%; border-collapse:collapse; font-family:"Noto Sans CJK SC"; font-size:8.1pt; }
th,td { border:0.5pt solid #b8c6d3; padding:2.6pt 3.6pt; vertical-align:top; }
th { background:#eef4f9; }
ul { margin:2pt 0 4pt 0; padding-left:1.5em; } li { margin-bottom:2pt; }
.foot { margin-top:8pt; font-size:7.6pt; color:#6b7a8d; border-top:0.5pt solid #cfd9e2; padding-top:4pt; }
b { color:#17395b; }
"""

H = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>企业数据资产目录与质量巡检：一页纸摘要</h1>
<div class="sub">云栖生活用品有限公司 · 数据治理专项（题目A）· 巡检基准日 2026-12-01 · 张三 / 20230001</div>

<div class="row">
<div class="kpi"><div class="l">综合质量分</div><div class="v">{V2['total']}</div><div class="n">v1 {V1['total']} · 可比口径 {COMP['total']}</div></div>
<div class="kpi"><div class="l">资产规模</div><div class="v">4 表 / 39 字段</div><div class="n">v1 为 3 表 31 字段</div></div>
<div class="kpi"><div class="l">问题条目</div><div class="v">{n(V2['issues_count'])}</div><div class="n">35 条规则 · 高严重 {n(V2['issues_by_sev'].get('高', 0))} 条</div></div>
<div class="kpi"><div class="l">金额类敞口</div><div class="v">{n(abs(RISK['neg_pay_amount']) + RISK['dup_pay'] + RISK['gap_abs'])} 元</div><div class="n">占已完成销售额 3.7%</div></div>
</div>

<h2>问题：三套系统各说各话，报表每月要「对数」两天</h2>
<p>客户、商品、订单分别来自 CRM、商品中心、交易系统，字段命名、日期格式、渠道取值与必填约束都不统一。企业没有数据字典，
字段含义靠口口相传；业务方的口述与数据本身至少 6 处不一致（如「渠道只有三种」实际有 7 种写法、「成本不会空」实际空了 5.10%）。</p>

<h2>方法：先验证事实，再量化问题，最后折算成钱</h2>
<p>①用「去重计数 + 行数与业务对象之比」验证粒度与主键，得到订单表一行 = 一个订单行（18,000 单 / 25,997 行）；
②按完整性、一致性、有效性、唯一性、参照完整性、及时性六维设计 26→35 条规则，规则可重复执行、命中可定位到 CSV 行号；
③建立 0—100 质量分模型（维度权重 25/25/20/15/10/5），做单维度 ±10pp 的敏感性分析；
④40 行人工台账与机器巡检按「行 × 类」240 格逐格对账；⑤把问题折算成金额敞口，按影响排序。</p>

<h2>关键发现</h2>
<ul>
<li><b>平均分掩盖风险集中</b>：总分 {V2['total']} 分看似良好，但订单表 {n(RISK['gap_rows'])} 行金额勾稽不平（绝对差 {n(RISK['gap_abs'])} 元）、
{n(RISK['neg_pay_rows'])} 行实付为负（{n(RISK['neg_pay_amount'])} 元）、{RISK['dup_rows']} 行完全重复（虚增 {n(RISK['dup_pay'])} 元）。</li>
<li><b>退款口径双向失效</b>：200 笔退款中 {RISK['status_conflict_rows']} 笔对应订单状态不是「已退款」；反向看 {n(RISK['refunded_order_rows'])} 行「已退款」订单只有 13 行有退款流水。退款率目前不可用。</li>
<li><b>客户维度失真</b>：客户编号空 1,020 行 + 孤儿 {RISK['orphan_cust_rows']} 行，涉及 {n(RISK['orphan_cust_pay'])} 元订单无法归属到客户，会员复购与客单价的分母都不可信。</li>
<li><b>分数不能指导整改</b>：权重上下调 10 个百分点，总分变动 ≤0.34 分。整改必须按金额敞口排序。</li>
</ul>

<h2>建议（按影响排序，前两项建议本月内完成）</h2>
<table>
<tr><th style="width:5%">优先级</th><th style="width:26%">做什么</th><th style="width:14%">谁负责</th><th class="num" style="width:12%">影响规模</th><th style="width:11%">工作量</th><th style="width:32%">怎么验收</th></tr>
<tr><td>P0</td><td>退款流水与订单状态双向勾稽（增「部分退款」状态、写入即回写、联合主键约束）</td><td>IT 部 / 财务部</td>
<td class="num">{n(RISK['refunded_no_flow_pay'])} 元</td><td>5 人日</td><td>重跑 S06/S09 命中为 0，退款率可双向复算</td></tr>
<tr><td>P0</td><td>金额类脏值清理（改价留痕字段、禁止负值与零值入库、重复行去重 + 幂等写入）</td><td>IT 部 / 财务部</td>
<td class="num">{n(abs(RISK['neg_pay_amount']) + RISK['dup_pay'])} 元</td><td>3 人日</td><td>重跑 S01/V01/V03/V04/U01 命中为 0</td></tr>
<tr><td>P1</td><td>客户编号必填或强制选「散客」；277 行孤儿按手机号回溯补录</td><td>客服部 / IT 部</td>
<td class="num">{n(RISK['orphan_cust_pay'])} 元</td><td>4 人日</td><td>重跑 C01/F01；会员覆盖率 95.0%→100%</td></tr>
<tr><td>P1</td><td>渠道与品类枚举标准化（映射表唯一出口 + 系统侧枚举校验）</td><td>运营部 / 商品部</td>
<td class="num">{n(RISK['dirty_channel_pay'])} 元</td><td>2 人日</td><td>重跑 V05/V06 命中为 0，新数据不得出现旧值</td></tr>
</table>

<h2>限制（结论的边界）</h2>
<p>人工台账仅 40 行，检出率 100% 只代表「这 40 行没有分歧」；门店主数据未提供，S99 等非法值只能标「待确认」；
金额敞口按实付直接汇总、未扣税、含取消与待支付订单，属上限估计，不能直接当财务口径；成本金额为推算值这一判断有证据但仍是推断。</p>

<div class="foot">数据来源：课程素材包 90_原始数据/（模拟脱敏数据）。全部数字可由 02_分析/计算脚本/run_pipeline.py 一键复算；
图表见 06_过程/图表/，明细见 02_分析/中间结果/。仅用于课程分析，不构成经营或投资建议。</div>
</body></html>"""

os.makedirs(OUT, exist_ok=True)
hp = os.path.join(OUT, "一页纸摘要.html")
with open(hp, "w", encoding="utf-8") as f:
    f.write(H)
from weasyprint import HTML
HTML(hp).write_pdf(os.path.join(OUT, "20230001-张三-企业数据资产目录与质量巡检助手-一页纸摘要.pdf"))
print("一页纸摘要 done")
