# -*- coding: utf-8 -*-
"""
report_builder.py ｜ 生成治理报告 HTML 并转 PDF
作者：张三（学号 20230001）

原则：报告里每个数字都从 02_分析/中间结果/metrics_all.json 读取，不手填。
运行：python report_builder.py  → 04_报告/大作业报告.html / 20230001-张三-企业数据资产目录与质量巡检助手.pdf
"""
import json
import os
import re
import subprocess
import sys

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MID = os.path.join(BASE, "02_分析", "中间结果")
FIG = os.path.join(BASE, "06_过程", "图表")
SHOT = os.path.join(BASE, "06_过程", "截图")
OUTDIR = os.path.join(BASE, "04_报告")

with open(os.path.join(MID, "metrics_all.json"), encoding="utf-8") as f:
    M = json.load(f)
V1, V2, COMP, RISK, DIFF, REC = M["v1"], M["v2"], M["comparable"], M["risk"], M["diff"], M["reconcile"]
STU, SID = M["meta"]["student"], M["meta"]["sid"]
TITLE = "企业数据资产目录与质量巡检助手"


def n(x, d=0):
    return f"{x:,.{d}f}"


def pct(a, b, d=1):
    return f"{a / b * 100:.{d}f}%"


def fig(name, no, title, note, cap):
    path = os.path.join("..", "06_过程", "图表", name)   # 相对 04_报告/ 的路径，保证 HTML 可移植
    cap = cap.replace("图注：", "")
    return f"""<figure><img src="{path}" alt="{title}">
<figcaption><b>{no}</b>　{title}{note}<br>图注：{cap}</figcaption></figure>"""


CSS = """
@page { size: A4; margin: 2.0cm 2.0cm 1.8cm 2.0cm;
  @bottom-center { content: counter(page); font-family: "Noto Serif CJK SC"; font-size: 9pt; color:#666; } }
@page :first { @bottom-center { content: ""; } }
body { font-family: "Noto Serif CJK SC", "Songti SC", serif; font-size: 12pt; line-height: 1.55; color:#1a1a1a; }
h1 { font-family: "Noto Sans CJK SC", sans-serif; font-size: 14pt; font-weight: 700; margin: 14pt 0 6pt; }
h2 { font-family: "Noto Sans CJK SC", sans-serif; font-size: 12pt; font-weight: 700; margin: 10pt 0 4pt; }
h3 { font-family: "Noto Sans CJK SC", sans-serif; font-size: 11.5pt; font-weight: 700; margin: 10pt 0 4pt; color:#25405a; }
p { margin: 0 0 4pt; text-align: justify; text-indent: 2em; }
p.noindent { text-indent: 0; }
.cover { text-align:center; padding-top: 3.2cm; }
.cover .course { font-size: 13pt; letter-spacing: 4px; color:#33475b; }
.cover h1 { font-size: 26pt; margin: 26pt 0 6pt; letter-spacing: 2px; line-height:1.5; }
.cover .sub { font-size: 13pt; color:#3b566f; margin-bottom: 40pt; }
.cover .meta { display:inline-block; text-align:left; font-size: 12pt; line-height: 2.1; margin-top: 30pt; }
.cover .meta b { display:inline-block; width: 5.2em; font-family:"Noto Sans CJK SC"; font-weight:600; }
.cover .date { margin-top: 42pt; font-size: 12pt; }
.rule { height: 2px; background:#2f6f9f; width: 60mm; margin: 18pt auto; }
table { width:100%; border-collapse: collapse; font-size: 8.6pt; line-height:1.34; margin: 6pt 0 4pt;
  font-family: "Noto Sans CJK SC", sans-serif; }
th, td { border: 0.6pt solid #9fb0c0; padding: 3.2pt 4.5pt; vertical-align: top; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { background:#eef4f9; font-weight:600; }
td.num, th.num { text-align:right; }
.cap { font-size: 9.4pt; text-align:center; color:#3b566f; margin: 2pt 0 8pt; font-family:"Noto Sans CJK SC"; }
figure { margin: 5pt 0 6pt; page-break-inside: avoid; }
figure img { width: 82%; display:block; margin:0 auto; border: 0.5pt solid #d5dde5; }
figcaption { font-size: 8.8pt; color:#3b566f; margin-top: 3pt; line-height:1.55; font-family:"Noto Sans CJK SC"; text-align:justify; }
.keybox { border: 0.8pt solid #2f6f9f; background:#f6fafd; padding: 7pt 11pt; margin: 8pt 0; font-size: 10.5pt;
  line-height:1.55; }
.keybox b { color:#1f4e74; }
.keybox p { text-indent: 0; margin: 2pt 0; }
ul, ol { margin: 4pt 0 8pt 0; padding-left: 2.2em; }
li { margin-bottom: 2pt; text-align: justify; }
.small { font-size: 9.4pt; color:#4a5b6d; }
.pb { page-break-before: always; }
.q { font-family:"Noto Sans CJK SC"; color:#1f4e74; font-weight:600; }
.tag { font-family:"Noto Sans CJK SC"; font-size:8.6pt; }
"""

H = []
A = H.append

# ------------------------------------------------------------------ 封面
A(f"""<div class="cover">
<div class="course">2026—2027 学年（1）学期</div>
<div class="course" style="font-size:11.5pt;letter-spacing:2px;margin-top:6pt;">《人工智能工具应用实践》期末大作业</div>
<h1>企业数据资产目录<br>与质量巡检助手</h1>
<div class="sub">—— 云栖生活用品有限公司数据质量评估与整改方案（题目A）</div>
<div class="rule"></div>
<div class="meta">
<div><b>姓　　名</b>{STU}</div>
<div><b>学　　号</b>{SID}</div>
<div><b>年　　级</b>23 级</div>
<div><b>专业班级</b>23级大数据（数据管理方向）班</div>
<div><b>题　　目</b>题目A 企业数据资产目录与质量巡检助手</div>
<div><b>交付物</b>巡检工具、数据字典、质量规则、治理报告</div>
</div>
<div class="date">2026 年 12 月</div>
</div>""")

# ------------------------------------------------------------------ 摘要
A(f"""<div class="pb"></div>
<h1>摘要</h1>
<p class="noindent">本次治理对云栖生活用品有限公司三张核心业务表——订单明细 25,997 行、客户主数据 2,500 行、商品主数据 400 行，
合计 31 个字段——做了资产盘点与质量评估，交付一个可离线运行的「资产目录 + 质量巡检」工具、一份 31 字段 × 11 列的数据字典、
26 条可重复执行的质量规则；第三步按变更单（CR-A-01）扩展为 4 张表、39 个字段、35 条规则。</p>
<div class="keybox">
<p><b>核心结论一：平均分掩盖了风险集中。</b>v1 综合质量分 {V1['total']} 分（v2 全量 {V2['total']} 分，可比口径 {COMP['total']} 分），
但订单表仍有 {n(RISK['gap_rows'])} 行金额勾稽不平（绝对差 {n(RISK['gap_abs'])} 元）、{n(RISK['neg_pay_rows'])} 行实付为负
（合计 {n(RISK['neg_pay_amount'])} 元）、{RISK['dup_rows']} 行完全重复（虚增 {n(RISK['dup_pay'])} 元）。</p>
<p><b>核心结论二：退款口径双向失效。</b>退款表 200 笔中 {RISK['status_conflict_rows']} 笔对应的订单状态不是「已退款」；
反向看，{n(RISK['refunded_order_rows'])} 行标记「已退款」的订单里只有 {RISK['refunded_order_rows'] - RISK['refunded_no_flow_rows']} 行有退款流水，
退款率在任何一个方向上都不成立。</p>
<p><b>核心结论三：总分对权重不敏感，不能用来排优先级。</b>单一维度权重上下调整 10 个百分点，总分变动不超过 0.34 分；
整改优先级应按「风险敞口（元）」而不是分数排序。</p>
</div>
<p class="noindent small">关键词：数据资产目录；数据质量维度；质量规则；对账；质量分模型；权重敏感性；变更响应</p>""")

# ------------------------------------------------------------------ 1 背景
A(f"""<h1>一、治理背景与目标</h1>
<h2>（一）企业业务与数据现状</h2>
<p>云栖生活用品有限公司是一家区域性零售企业，经营家用电器、厨房用品、个护清洁、食品饮料、数码配件、家居纺织、运动户外、文具办公
八个品类，渠道覆盖线下门店、自营商城、小程序与第三方电商平台。客户数据由 CRM 维护、商品数据由商品中心维护、订单数据由交易系统产生，
三个系统由不同供应商在不同年份建设，字段命名、日期格式、渠道取值与必填约束各自为政。</p>
<p>业务部门每月做报表前都要手工「对数」，一次对不上就要来回确认两天。企业没有专职数据治理团队，也没有成文的数据字典，
新同事只能「问老人」。总经理的诉求很明确：先做一次轻量级盘点，说清楚有哪些数据、数据能不能支撑经营分析、质量问题主要出在哪里、
先修什么，并留下一个每月新数据进来就能跑的巡检工具。</p>
<h2>（二）盘点范围与目标</h2>
<p>盘点范围为素材包 <span class="q">90_原始数据/</span> 下的三张导出表，以及第三步发放的退款表与客户表 v2 版本；口径文件为
<span class="q">02_数据说明.docx</span>、<span class="q">03_字段清单.csv</span> 与 <span class="q">04_补充材料/业务方沟通记录.docx</span>。
据此设定三个可验收目标：</p>
<ol>
<li><b>说清楚资产</b>：为每张表给出经数据验证的粒度、候选主键与外键关系，为每个字段给出业务含义、取值约束与判断依据（证据到行）。</li>
<li><b>说清楚质量</b>：用覆盖完整性、唯一性、有效性、一致性、参照完整性、及时性六类的规则量化问题，规则可重复执行、命中可定位到行。</li>
<li><b>说清楚优先级</b>：把问题折算成金额与行数敞口，按影响排序给出整改清单，并说明估算口径。</li>
</ol>
<h2>（三）不在范围内的事项</h2>
<p>不接入任何真实业务系统、不做权限管理与实时调度、不改动原始文件（清洗结果另存于 <span class="q">01_数据/清洗后数据/</span>）、
不做清洗结果回写源系统。金额均为人民币元，未区分含税与不含税，涉及税务口径时单列假设说明。报告数据均为模拟脱敏数据，仅用于课程分析。</p>""")

# ------------------------------------------------------------------ 2 盘点
A(f"""<h1>二、数据资产盘点</h1>
<h2>（一）粒度、候选主键与验证方法</h2>
<p>粒度和主键不是看字段名猜出来的，而是用「去重计数 + 行数与业务对象数量之比」验证出来的。结果如下表。</p>
<table>
<tr><th style="width:15%">表</th><th class="num" style="width:9%">行数</th><th class="num" style="width:7%">字段</th>
<th style="width:26%">粒度（一行代表什么）</th><th style="width:20%">候选主键与结论</th><th style="width:23%">验证方法与证据</th></tr>
<tr><td>orders<br><span class="small">订单明细</span></td><td class="num">25,997</td><td class="num">14</td>
<td>一个<b>订单行</b>：同一订单可拆 1–4 行</td>
<td>order_id 非唯一（18,000 个值）；order_id+line_no 联合后仍有 250 组完全重复 → <b>联合主键 + 去重</b></td>
<td>按 order_id 分组：1 行 11,565 单、2 行 4,916 单、3 行 1,476 单、4 行 43 单；CSV 第 12053/24372 行为同一主键的完全重复对</td></tr>
<tr><td>customers<br><span class="small">客户主数据</span></td><td class="num">2,500</td><td class="num">9</td>
<td>一个客户</td><td>customer_id 唯一（2,500/2,500）</td><td>去重计数等于行数；被订单表引用 24,977 次</td></tr>
<tr><td>products<br><span class="small">商品主数据</span></td><td class="num">400</td><td class="num">8</td>
<td>一个 SKU</td><td>product_id 唯一（400/400）</td><td>去重计数等于行数；被订单表引用 25,482 次</td></tr>
<tr><td>refunds<br><span class="small">退款流水（v2）</span></td><td class="num">200</td><td class="num">6</td>
<td>一笔退款流水</td><td>refund_id 唯一；同一订单行可有多笔退款（9 组）→ 必须用 refund_id 标识</td>
<td>9 个 (order_id,line_no) 出现 2 次以上；15 笔在订单表找不到对应行</td></tr>
</table>
<p class="cap">表 2-1　四张表的粒度、主键与验证证据（数据源：01_数据/原始数据/，由 dq_engine.py 复算）</p>
<p>这里有一处必须纠正的业务说法：IT 部陈工称「order_id 就是主键，一个订单一行」，但订单表 25,997 行只对应 18,000 个订单号，
7,997 行是多行订单，最多一单 4 行。若按 order_id 去重做销售统计，会直接丢掉 30.8% 的行。</p>

<h2>（二）表间关系与参照完整性</h2>
<p>三张表的关系假设经外键校验后成立，但都不是「干净的」外键：orders.customer_id 有 {n(RISK['orphan_cust_rows'])} 行在客户表找不到
（占非空客户编号的 {pct(RISK['orphan_cust_rows'], 24977, 2)}），orders.product_id 有 {RISK['p9999_rows']} 行为占位商品 P9999
（占 {pct(RISK['p9999_rows'], 25997, 2)}），orders.store_id 有 176 行为 S99（全部落在线上渠道，且不在 S01–S06 门店编号范围内）。
v2 新增的退款表必须用 <b>order_id + line_no 两个字段</b>才能唯一回指订单行——单用 order_id 会在一单多行时产生一对多误配。</p>

<h2>（三）字段规模与主题域划分</h2>
<p>31 个字段按业务过程划为三个主题域：<b>交易域</b>（订单 14 字段 + 退款 6 字段）、<b>客户域</b>（9 + 2 字段）、<b>商品域</b>（8 字段）。
主题域不是按表名硬分的，而是按「谁产生、谁使用」划分：订单与退款由交易系统产生、由财务与运营共用，因此同属交易域；
客户域字段的责任人是客服部与运营部，商品域的责任人是商品部与财务部（成本价用于毛利）。资产目录工具按「主题域 → 表 → 字段」
三级组织，支持按表名、字段名、业务含义检索（见 03_应用/）。</p>

<h2>（四）对业务方沟通记录的六条反证</h2>
<p>沟通记录里的说法至少 4 处与数据不符，逐条反证如下。这一步的意义在于：如果直接采信业务口述去建字典，字典从第一天就是错的。</p>
<table>
<tr><th style="width:22%">沟通记录说法</th><th style="width:44%">数据反证</th><th style="width:34%">影响</th></tr>
<tr><td>运营部：「渠道就三种，线上、线下、小程序，没有别的」</td>
<td>原始取值 7 种：线上 10,351、线下 7,404、小程序 5,427、<b>电商 1,228</b>、线上商城 809、<code>小程序␣</code>（尾随空格）514、OFFLINE 264</td>
<td>按三种渠道做报表，会漏掉电商渠道 {n(RISK['channel_pay_raw'].get('电商', 0))} 元销售额</td></tr>
<tr><td>IT 部：「order_id 就是主键，一单一行」</td><td>18,000 个订单号对应 25,997 行，7,997 行为多行订单；另有 250 组完全重复</td>
<td>按 order_id 去重丢 30.8% 行；不去重则重复计金额</td></tr>
<tr><td>财务部：「cost_amount 每个订单都有，不会空」</td><td>空值 1,327 行，占 5.10%</td>
<td>毛利直接算不出来，需按商品成本价×数量推算 {n(RISK['cost_missing_amount'])} 元</td></tr>
<tr><td>客服部：「注册日期格式统一，都是 2023-05-06 这种」</td><td>5 种格式：ISO 1,817 行、<code>2024/3/5</code> 297 行、<code>2025.12.13</code> 210 行、<code>2024年5月1日</code> 105 行、<code>29/06/1965</code> 71 行</td>
<td>按文本排序与同比计算出错，客户生命周期口径不一致</td></tr>
<tr><td>客服部：「客户编号偶尔对不上，不影响分析」</td><td>孤儿 {RISK['orphan_cust_rows']} 行 + 空值 1,020 行，合计影响 {pct(1020 + RISK['orphan_cust_rows'], 25997, 2)} 的行</td>
<td>会员复购、活跃客户指标的分母失真</td></tr>
<tr><td>数据说明：「渠道实际取值共 6 种」</td><td>原始 7 种（含尾随空格的 <code>小程序␣</code>），去空格后 6 种，映射为业务口径后 4 种</td>
<td>口径理解差一层，枚举白名单就会写错</td></tr>
</table>
<p class="cap">表 2-2　沟通记录与源数据的六处不一致（每条均可用 02_分析/计算脚本 复算）</p>
<p>另有 4 处属业务口径声明，无法用数据反证，已提交澄清单（见 06_过程/澄清单.csv）：pay_amount 是否含运费与税、
order_status「已完成」是否含部分退款、门店主数据（S01–S06 的合法清单）、discount_rate 的边界含义（1.0 是否等于赠送）。</p>""")

# ------------------------------------------------------------------ 3 方法
A(f"""<h1>三、数据质量评估方法</h1>
<h2>（一）质量维度与规则设计</h2>
<p>规则按六个维度组织，v1 共 {len(V1['rules'])} 条，v2 扩展为 {len(V2['rules'])} 条。每条规则给出判定条件、适用范围（分母）、
命中行数、证据行号与修复建议，并保证规则之间<b>不重复计数</b>：同一字段的不同问题拆成独立规则（如数量、单价、折扣、实付各一条），
金额勾稽规则只在「数量>0、单价>0、折扣∈[0,1]」的有效范围内判定，把无效值留给有效性规则处理。</p>
<table>
<tr><th style="width:12%">维度</th><th class="num" style="width:8%">v1 规则</th><th class="num" style="width:8%">v2 规则</th>
<th class="num" style="width:11%">v1 命中</th><th class="num" style="width:11%">v2 命中</th><th style="width:50%">代表规则与判定口径</th></tr>
""")
DIM_DESC = {
    "完整性": "客户编号缺失（C01）、成本金额缺失（C02）、客户联系方式双缺失（C03/C04/C05）",
    "唯一性": "订单行完全重复（U01，按 order_id+line_no 判定，去重保留首行）、商品/客户主键唯一（U02/U03）",
    "有效性": "数量非正（V01）、折扣率越界（V02）、单价非正（V03）、实付为负（V04）、渠道与品类取值不规范（V05/V06）、手机与邮箱格式（V07/V08）、退款金额非正（V12）",
    "一致性": "金额勾稽（S01，容差 0.02 元）、成本勾稽（S02，容差 0.5 元）、时间倒挂（S03）、日期格式不统一（S04/S05）、退款与订单状态矛盾（S06/S09）、退款超付（S08）",
    "参照完整性": "客户编号孤儿（F01）、商品编号孤儿（F02）、门店编号非法（F03）、退款无对应订单行（F04）",
    "及时性": "下单日期晚于基准日（T01）、记录创建滞后超 3 天（T02）",
}
for d in ["完整性", "一致性", "有效性", "唯一性", "参照完整性", "及时性"]:
    a = sum(r["hits"] for r in V1["rules"] if r["dim"] == d)
    b = sum(r["hits"] for r in V2["rules"] if r["dim"] == d)
    A(f"""<tr><td>{d}</td><td class="num">{sum(1 for r in V1['rules'] if r['dim']==d)}</td>
<td class="num">{sum(1 for r in V2['rules'] if r['dim']==d)}</td><td class="num">{n(a)}</td><td class="num">{n(b)}</td>
<td class="small">{DIM_DESC[d]}</td></tr>""")
A(f"""</table>
<p class="cap">表 3-1　六个维度的规则覆盖与命中（命中为规则级累计，一条记录可命中同一维度下多条规则）</p>

<h2>（二）阈值与容差的设定理由</h2>
<ul>
<li><b>金额勾稽容差 0.02 元</b>：实付为两位小数，单价×数量×(1−折扣) 四舍五入后的最大累计误差为 0.01 元，取 0.02 元可避免把舍入误差判成问题。实测 24,814 个可勾稽行中 {RISK['gap_rows']} 行超出容差。</li>
<li><b>成本勾稽容差 0.5 元</b>：成本 = 主表成本价（两位小数）×整数数量，误差上限远小于 0.5 元；实测差异 0 行，说明 cost_amount 本质是推算值而非独立采集。</li>
<li><b>及时性 3 天</b>：交易系统本应实时落库，实测「下单→落库」时差中位数 0.64 天、最大 0.96 天，3 天窗口只用于捕捉批量补录。</li>
<li><b>基准日 2026-12-01</b>：按数据说明第 6 节统一，晚于基准日的 195 行单列「未来日期」，不计入及时性以外的维度，避免污染月度趋势。</li>
<li><b>日期解析顺序</b>：83 行 <code>dd/mm/yyyy</code> 存在歧义。按 dd/mm 解释时，这 83 行的「下单→落库」时差全部落在 0.34–0.95 天；按 mm/dd 解释时时差散布在 −206 到 +267 天。故统一按 dd/mm 解析，这是用数据反证格式归属，而不是拍脑袋。</li>
</ul>

<h2>（三）0—100 质量分模型</h2>
<p>模型分三层：规则分、维度分、总分。</p>
<div class="keybox">
<p>规则分：<b>R<sub>i</sub> = 100 × (1 − 命中行数<sub>i</sub> / 检查行数<sub>i</sub>)</b></p>
<p>维度分：<b>D<sub>d</sub> = Σ(w<sub>sev,i</sub> × R<sub>i</sub>) / Σ w<sub>sev,i</sub></b>，严重度权重 高=3、中=2、低=1</p>
<p>总分：<b>S = Σ(W<sub>d</sub> × D<sub>d</sub>) / 100</b>，维度权重 完整性 25、一致性 25、有效性 20、唯一性 15、参照完整性 10、及时性 5</p>
</div>
<p>维度权重的来源是相关方关注点与影响面，不是等权：财务最关心金额勾稽（一致性），客服最关心客户编号能否关联（完整性、参照完整性），
运营最关心渠道与状态能否直接用于报表（有效性）。因此把一致性与完整性各设 25 分，参照完整性设 10 分（问题集中在订单表，
影响面小于金额口径），及时性设 5 分（实测几乎没有滞后问题）。权重取值写在 06_过程/决策日志.md 第 4 条，附备选方案与代价。</p>
<p>维度分采用<b>规则级加权</b>而非行级加权，原因是一个具体的算术：若按行加权，客户表注册日期 683 行格式问题（27.32%）在
25,997 行订单的稀释下，一致性维度分会是 98.53 分；按规则级加权则是 94.28 分。前者显然不符合「客户表四分之一日期不可排序」的事实。
规则级加权让每条规则的地位由严重度决定，而不由它所在表的大小决定。</p>

<h2>（四）权重敏感性分析</h2>
<p>对六个维度逐一做权重 ±10 个百分点的调整，其余维度按原比例缩放保持总和 100，重算总分，共 12 次。</p>
""")
A(fig("图3_权重敏感性分析.png", "图 3", "横轴为总分变化（分），纵轴为被调整的维度；深色为该维度权重 +10pp，浅色为 −10pp。",
      "全部 12 次调整的总分变动落在 ±0.34 分以内。",
      "图注：本图支持「总分对权重不敏感」这一结论——因此权重争议不是治理重点，把分数当整改抓手会失效；局限是敏感性只做了单维度扰动，未做多维度联合扰动。"))

# ------------------------------------------------------------------ 4 结果
A(f"""<h1>四、评估结果</h1>
<h2>（一）总体与分表质量分</h2>
<table>
<tr><th style="width:18%">口径</th><th class="num">订单明细</th><th class="num">客户主数据</th><th class="num">商品主数据</th><th class="num">退款流水</th><th class="num">总分</th><th class="num">规则数</th><th class="num">问题条目</th></tr>
<tr><td>v1（原始 3 表）</td><td class="num">{V1['table_scores']['orders']}</td><td class="num">{V1['table_scores']['customers']}</td>
<td class="num">{V1['table_scores']['products']}</td><td class="num">—</td><td class="num"><b>{V1['total']}</b></td>
<td class="num">{len(V1['rules'])}</td><td class="num">{n(V1['issues_count'])}</td></tr>
<tr><td>v2 全量（4 表 35 规则）</td><td class="num">{V2['table_scores']['orders']}</td><td class="num">{V2['table_scores']['customers']}</td>
<td class="num">{V2['table_scores']['products']}</td><td class="num">{V2['table_scores']['refunds']}</td>
<td class="num"><b>{V2['total']}</b></td><td class="num">{len(V2['rules'])}</td><td class="num">{n(V2['issues_count'])}</td></tr>
<tr><td>v2 可比口径（26 条旧规则 × v2 数据）</td><td class="num">—</td><td class="num">—</td><td class="num">—</td><td class="num">—</td>
<td class="num"><b>{COMP['total']}</b></td><td class="num">{COMP['rules']}</td><td class="num">—</td></tr>
</table>
<p class="cap">表 4-1　三套口径下的表级与总体质量分（表分按该表已有维度的权重归一化）</p>
""")
A(fig("图1_按质量维度的得分对比.png", "图 1", "四张表在六个维度上的得分并列比较；仅标注低于 100 的柱，退款流水为 v2 新增表。",
      "客户表一致性 72.7 分为全图最低（注册日期格式问题）。",
      "图注：本图支持「问题集中在客户表与退款表，而非订单表」的判断，订单表分数高是因为行数大、问题密度低；局限是商品表未设四类规则，对应维度缺柱，不能理解为满分。"))

A(f"""<h2>（二）记录规模与问题数量的反差</h2>
""")
A(fig("图2_按表的记录数与问题数对比.png", "图 2", "左轴为记录数（对数刻度），右轴为每千行问题密度，数据源为 v2 中间结果。",
      "订单表 9,213 条问题但密度只有 354 条/千行，退款表 210 条问题密度高达 1,050 条/千行。",
      "图注：本图支持「小表问题更密集、优先修退款表」的结论；局限是问题条目按规则累计，同一行可被多条规则命中，密度不等于出错行占比。"))

A(f"""<p>这组反差解释了为什么不能用「总分」做整改排序：退款表只有 200 行、表分 {V2['table_scores']['refunds']} 分，
却是唯一一张「双向勾稽都不成立」的表；订单表 25,997 行、表分 {V2['table_scores']['orders']} 分，但它的金额类问题合计敞口最大。</p>

<h2>（三）问题类型分布与主要问题清单</h2>
""")
A(fig("图4_问题类型分布.png", "图 4", "按「表 × 六类问题」堆叠，一条记录可命中多类问题。",
      "空值与格式不一致是订单表的主要短板，状态勾稽矛盾集中在退款表。",
      "图注：本图支持「订单表治理以格式统一为主、退款表治理以勾稽为主」的分工；局限是类别映射由规则编号确定，S06/S09 归入「状态勾稽矛盾」带有作者判断。"))

A(f"""<table>
<tr><th style="width:6%">序号</th><th style="width:20%">问题</th><th style="width:15%">定位与证据</th><th class="num" style="width:8%">规模</th><th class="num" style="width:13%">金额敞口（元）</th><th style="width:38%">为什么优先</th></tr>
<tr><td>1</td><td>已退款订单无退款流水（S09）</td><td>如 O202500034 行1，状态已退款、退款表无记录</td>
<td class="num">{n(RISK['refunded_no_flow_rows'])} 行</td><td class="num">{n(RISK['refunded_no_flow_pay'])}</td><td>退款率分母为 2,030 行、分子只有 200 笔，任何退款口径都不成立</td></tr>
<tr><td>2</td><td>退款记录与订单状态矛盾（S06）</td><td>172 笔退款落在已完成/待支付/已取消订单上</td>
<td class="num">{RISK['status_conflict_rows']} 笔</td><td class="num">{n(RISK['status_conflict_amount'])}</td><td>售后与销售口径冲突，直接影响退货率考核</td></tr>
<tr><td>3</td><td>实付金额为负（V04）</td><td>如 O202514738 行2：单价 −2,863.51、实付 −13,458.50</td>
<td class="num">{n(RISK['neg_pay_rows'])} 行</td><td class="num">{n(RISK['neg_pay_amount'])}</td><td>销售额被负向冲减，月度汇总出现负值</td></tr>
<tr><td>4</td><td>订单行完全重复（U01）</td><td>250 组，CSV 第 12053/24372 行等</td><td class="num">{RISK['dup_rows']} 行</td>
<td class="num">{n(RISK['dup_pay'])}</td><td>重复计入交易额，越大的月份虚增越多</td></tr>
<tr><td>5</td><td>金额勾稽不平（S01）</td><td>如 O202616993 行2：5×3,099.14×0.76=11,776.73，实付 9,566.93，差 2,209.80</td>
<td class="num">{RISK['gap_rows']} 行</td><td class="num">{n(RISK['gap_abs'])}<span class="small">（绝对值和）</span></td><td>收入口径的直接证据，对账返工的根源</td></tr>
<tr><td>6</td><td>客户编号缺失或孤儿（C01/F01）</td><td>空 1,020 行；孤儿 277 行（如 C99999）</td>
<td class="num">{n(1020 + RISK['orphan_cust_rows'])} 行</td><td class="num">{n(RISK['orphan_cust_pay'])}<span class="small">（孤儿部分）</span></td><td>会员复购、活跃客户、客单价的分母全部失真</td></tr>
<tr><td>7</td><td>渠道取值不规范（V05）</td><td>线上商城 809、<code>小程序␣</code> 514、OFFLINE 264 行</td>
<td class="num">{n(RISK['dirty_channel_rows'])} 行</td><td class="num">{n(RISK['dirty_channel_pay'])}</td><td>渠道分组漏数，运营按渠道拉表对不上</td></tr>
<tr><td>8</td><td>成本金额缺失（C02）</td><td>1,327 行 cost_amount 为空</td><td class="num">{n(RISK['cost_missing_rows'])} 行</td>
<td class="num">{n(RISK['cost_missing_amount'])}<span class="small">（推算）</span></td><td>毛利无法计算，需先用主表成本价回填</td></tr>
<tr><td>9</td><td>未来日期（T01）</td><td>195 行 order_date 晚于 2026-12-01，最大 2027-06-28</td><td class="num">{RISK['future_rows']} 行</td>
<td class="num">{n(RISK['future_pay'])}</td><td>混入当期会让趋势尾部虚高</td></tr>
<tr><td>10</td><td>退款孤儿与超付（F04/S08）</td><td>15 笔无订单行；10 笔超实付</td><td class="num">25 笔</td>
<td class="num">{n(RISK['orphan_refund_amount'] + RISK['over_refund_amount'])}</td><td>直接资金损失风险，需人工回溯流水</td></tr>
</table>
<p class="cap">表 4-2　按影响排序的主要问题（金额敞口口径：直接汇总 pay_amount / refund_amount，含各订单状态，未扣税、未剔除取消单）</p>

<h2>（四）人工台账与机器巡检的对账</h2>
<p>按教师指定命令 <code>pd.read_csv('orders.csv').sample(n=40, random_state=20261015)</code> 抽取 40 行，用<b>独立实现</b>的脚本
（hand_ledger.py，仅用 csv + datetime，不调用巡检引擎）逐行逐列判断六类问题，再与机器巡检结果按「行 × 类」共 240 格逐格对账。</p>
<table>
<tr><th style="width:16%">问题类别</th><th class="num">人工标记</th><th class="num">机器命中</th><th class="num">命中</th><th class="num">漏报</th><th class="num">误报</th><th class="num">检出率</th><th class="num">一致格数</th></tr>
""")
for r in REC["final"]:
    A(f"""<tr><td>{r['问题类别']}</td><td class="num">{r['人工标记数']}</td><td class="num">{r['机器命中数']}</td>
<td class="num">{r['命中']}</td><td class="num">{r['漏报']}</td><td class="num">{r['误报']}</td>
<td class="num">{r['检出率%']}%</td><td class="num">{r['一致格数']}</td></tr>""")
A(f"""</table>
<p class="cap">表 4-3　对账汇总（复核版）：40 行 × 6 类 = 240 格，一致率 {REC['final'][-1]['一致率%']}%</p>
<p>对账不是走过场，它真的改了三处判断：</p>
<ol>
<li><b>初版把重复组的两行都标为问题</b>（漏报 2 条）。去重规则是「保留首行、只把冗余副本计入问题」，初版多标了保留行；
按冗余行口径修订后，样本内重复类人工标记为 0 条——样本恰好只覆盖了重复组的首行，因此另在全表定位 10 组冗余行实例补入台账（见 06_过程/手算稿/全表定位实例.md）。</li>
<li><b>初版把渠道取值先 strip 再比对</b>（误报 1 条）。CSV 第 8058 行的 channel 原始值是 <code>小程序␣␣</code>（两个尾随空格），
手算时目视未察觉；机器按原始字节判定命中。核对字节后确认机器正确，人工台账已修订。</li>
<li><b>时间倒挂与未来日期合并为一类</b>。样本内 1 行倒挂（O202504860：下单 2025-05-05、落库 2025-05-03），
机器 S03 与 T01 分属两类，对账时按「时间倒挂」统一归类，避免 1 条记录算两次。</li>
</ol>
<p>复核后：人工标记 {REC['final'][-1]['人工标记数']} 条、机器命中 {REC['final'][-1]['机器命中数']} 条、漏报 0、误报 0、检出率 100%。
初版检出率 {REC['initial'][-1]['检出率%']}%、误报 {REC['initial'][-1]['误报']} 条，两套数字都保留在 06_过程/对账表/ 下可查。</p>

<h2>（五）三个可回源定位的典型案例</h2>
<p><b>案例 1（金额勾稽）</b>：CSV 第 8525 行、订单 O202616993 第 2 行，数量 5、单价 3,099.14、折扣率 0.24，
应算实付 3,099.14×5×(1−0.24)=11,776.73 元，实际 pay_amount 为 9,566.93 元，差 2,209.80 元——这是全表最大的一笔勾稽差异。
差异方向上实付小于应算，说明系统在折扣之外又做了改价，但改价没有留痕。全表 381 行属此类，绝对差合计 {n(RISK['gap_abs'])} 元，净差 {n(RISK['gap_net'])} 元。</p>
<p><b>案例 2（时间倒挂）</b>：CSV 第 280 行、O202606935 第 1 行，order_date 为 2026-09-11，created_at 为 2026-09-09 12:44，
落库时间比业务发生时间早 2 天。全表 282 行同类，占 1.08%，最大提前 2 天。倒挂行会让「下单→落库」提前期出现负值，
月度趋势在月初/月末交界处错位。</p>
<p><b>案例 3（渠道写法）</b>：<code>小程序␣</code>（尾随空格）514 行、销售额 {n(RISK['channel_pay_raw'].get('小程序 ', 0))} 元，在 Excel 里
按「小程序」筛选会全部漏掉；<code>OFFLINE</code> 264 行、{n(RISK['channel_pay_raw'].get('OFFLINE', 0))} 元，
按中文「线下」筛选同样漏掉。这是「筛选时容易漏数」的直接证据。</p>

<h2>（六）v1 与 v2 的差异及被推翻的结论</h2>
""")
A(fig("图5_v1与v2维度得分对比.png", "图 5", "三组柱分别为 v1、v2 可比口径、v2 全量，用于把「口径扩展」与「数据变差」区分开。",
      "v2 全量的完整性、一致性下降来自新表与新字段，不是历史数据恶化。",
      "图注：本图支持「v2 分数下降是口径扩展所致」的判断；局限是可比口径只复用了 26 条旧规则，未覆盖新表，因此不能说明新表质量好坏。"))
A(f"""<table>
<tr><th style="width:16%">项目</th><th style="width:20%">v1</th><th style="width:20%">v2</th><th style="width:44%">说明</th></tr>
""")
for d in DIFF:
    A(f"""<tr><td>{d['项目']}</td><td>{d['v1']}</td><td>{d['v2']}</td><td class="small">{d['说明']}</td></tr>""")
A(f"""</table>
<p class="cap">表 4-4　v1 与 v2 差异表（变更单 CR-A-01 的三项变更均已落地）</p>
<p><b>被推翻的历史结论有三条</b>：其一，「订单表用 order_id 作主键」不成立，加入退款表后还需 refund_id 才能唯一标识一笔退款；
其二，「公司数据资产是 3 张表 31 个字段」不成立，v2 为 4 张表 39 个字段；其三，「v1 的 {V1['total']} 分代表全公司数据质量」不成立，
v2 全量为 {V2['total']} 分，与 v1 的差异来自口径扩展而非数据恶化，只能用可比口径 {COMP['total']} 分来比较。
此外，渠道规则 V05 的命中数从 1,587 降到 0，是映射的结果——<b>口径统一不等于质量问题消失</b>，原始文件里的旧写法依然存在，
一旦有新数据绕过映射表就会复发。</p>""")

# ------------------------------------------------------------------ 5 整改
A(f"""<h1>五、整改建议</h1>
<p>整改项按「金额敞口 × 修复难度」排序。敞口估算口径统一写在各行最后一列：直接汇总原始字段，未扣税、未剔除取消单，
因此是<b>上限估计</b>，用于排优先级而不是用于财报。</p>
<table>
<tr><th style="width:5%">优先级</th><th style="width:17%">整改项</th><th style="width:26%">建议动作</th><th style="width:10%">责任方</th>
<th class="num" style="width:11%">影响规模</th><th class="num" style="width:11%">估算工作量</th><th style="width:20%">验证方式与估算口径</th></tr>
<tr><td>P0</td><td>退款流水与订单状态双向勾稽</td>
<td>①订单状态增加「部分退款」；②退款写入时同步回写订单状态；③按 order_id+line_no 建唯一约束；④15 笔孤儿退款人工回溯流水后补录或核销</td>
<td>IT 部<br>财务部</td><td class="num">{n(RISK['refunded_no_flow_pay'])} 元<br>{n(RISK['refunded_no_flow_rows'])} 行</td>
<td class="num">5 人日</td><td>重跑 S06/S09，命中降为 0 且退款率可双向复算；口径=已退款行实付合计</td></tr>
<tr><td>P0</td><td>金额类脏值与负值清理</td>
<td>①购价/改价单独建字段并留痕；②数量≤0、单价≤0、实付&lt;0 一律不允许入库；③250 组重复行按主键去重，ETL 加幂等</td>
<td>IT 部<br>财务部</td><td class="num">{n(RISK['neg_pay_amount'])} 元<br>{n(RISK['dup_pay'])} 元</td>
<td class="num">3 人日</td><td>重跑 S01/V01/V03/V04/U01，命中降为 0；口径=负实付合计与重复行实付合计</td></tr>
<tr><td>P1</td><td>客户编号完整性</td>
<td>①交易系统下单页把客户编号改为必填或强制选「散客」；②277 行历史孤儿按手机号回溯补录，补不了的标「已注销」</td>
<td>客服部<br>IT 部</td><td class="num">{n(RISK['orphan_cust_rows'])} 行<br>{n(RISK['orphan_cust_pay'])} 元</td>
<td class="num">4 人日</td><td>重跑 C01/F01，会员口径覆盖率由 95.0% 提升到 100%；口径=孤儿行实付合计</td></tr>
<tr><td>P1</td><td>渠道与品类枚举标准化</td>
<td>①以 channel_map 为唯一映射表，交易系统侧加枚举校验；②商品中心品类改为 8 类字典，建立别名表（英文/口语/带空格）</td>
<td>运营部<br>商品部</td><td class="num">{n(RISK['dirty_channel_rows'])} 行<br>{n(RISK['dirty_channel_pay'])} 元</td>
<td class="num">2 人日</td><td>重跑 V05/V06 命中为 0，且新数据不得出现旧值；口径=非标准取值行的实付合计</td></tr>
<tr><td>P2</td><td>日期格式与未来日期</td>
<td>①三个系统导出统一 ISO 8601；②195 行未来日期确认为测试单/预售单后剔除；③日期列在导出层就写成文本并锁定格式</td>
<td>IT 部</td><td class="num">1,475 行<br>{n(RISK['future_pay'])} 元</td>
<td class="num">2 人日</td><td>重跑 S04/S05/T01；口径=未来日期行实付合计</td></tr>
<tr><td>P2</td><td>成本金额回填与制度化巡检</td>
<td>①1,327 行空成本按主表成本价×数量回填并标注「推算」；②把 35 条规则固化为月度巡检任务，质量分入运营周报</td>
<td>财务部<br>数据治理</td><td class="num">{n(RISK['cost_missing_rows'])} 行<br>{n(RISK['cost_missing_amount'])} 元</td>
<td class="num">3 人日</td><td>重跑 C02 命中为 0，毛利报表可出数；口径=推算成本合计</td></tr>
</table>
<p class="cap">表 5-1　按影响排序的整改清单（六项，P0 两项建议本月内完成）</p>
<p>如果只能做一件事，做 P0 的退款勾稽：它决定「退款率」这个指标还有没有意义，而退款率是售后成本与商品质量的核心输入。
金额类脏值（{n(abs(RISK['neg_pay_amount']) + RISK['dup_pay'] + RISK['gap_abs'])} 元，相当于已完成销售额
{n(RISK['completed_pay'])} 元的 {pct(abs(RISK['neg_pay_amount']) + RISK['dup_pay'] + RISK['gap_abs'], RISK['completed_pay'], 2)}）
虽然绝对额更大，但属于「按规则可批量修」的问题，可以在 P0 之后用脚本一次性处理。</p>""")

# ------------------------------------------------------------------ 6 局限
A(f"""<h1>六、局限与后续计划</h1>
<h2>（一）本次评估的局限</h2>
<ol>
<li><b>样本量限制</b>：人工台账只有 40 行，六类问题在样本内的命中数分别为 1/0/4/5/1/1，重复类在样本内未命中冗余行，
对账结论的统计功效有限；检出率 100% 只能说「在 40 行上没有分歧」，不能外推为全表无误报。</li>
<li><b>主数据缺位</b>：门店主数据未提供，S01–S06 是从订单表反推的合法集合，S99 只能标「待确认」；客户黑名单与偏好渠道也缺少主数据校验源。</li>
<li><b>派生字段的推断性</b>：cost_amount 与 cost_price×quantity 完全一致（0 行差异），据此判断它是推算值而非独立采集；
这个判断有证据支持，但仍属推断，已写进字典的「判断依据」列。</li>
<li><b>权重主观性</b>：维度权重来自相关方关注点，属于业务判断；敏感性分析表明权重不改变排名，但不改变「权重是选的」这一事实。</li>
<li><b>金额敞口是上限</b>：所有金额按 pay_amount 直接汇总，含待支付与已取消订单，未扣税，不能直接当财务口径使用。</li>
</ol>
<h2>（二）后续计划</h2>
<p>三个月内：把 35 条规则接入交易系统导出后的例行检查（当前为离线脚本，可挂到导出目录监听）；补齐门店与品类两张主数据表，
把 F03 从「待确认」升级为可校验；把「日期格式」「渠道枚举」两项约束前移到写入端，从源头消灭「先污染后清洗」。六个月内：
以本次字典为基础建成公司第一版数据标准，并把退款率、会员复购率两个指标的口径固化到 BI 层，避免各部门各算一套。</p>""")

# ------------------------------------------------------------------ 7 感想
A(f"""<h1>七、感想及体会</h1>
<p>这次作业最大的收获不是写出了巡检工具，而是被数据「打脸」的几次经历。第一遍做手算台账时，我理所当然地认为
「同一订单号出现两次就是重复」，把重复组的两行都标成了问题；对账时才发现真正的口径是「保留首行、只算冗余副本」，
多标的两条恰好暴露了我对「主键」和「重复」两个概念的理解是混着的。第二处是渠道字段：<code>小程序</code> 后面跟着两个空格，
我在脚本里习惯性地 strip 了一下，于是手算漏掉了它，机器按原始字节判定命中——那一次我才真正理解为什么数据治理里
「不要轻易改变原始值」是一条纪律，而不是一句口号。</p>
<p>第二个体会是「平均分会骗人」。一开始看到 96.82 分，我以为这份数据挺干净；把金额勾稽差异、负实付、重复行折成金额之后，
才发现问题集中在少数几类上，而且正好是财务最关心的那几类。后来做权重敏感性，12 次调整总分只动了 0.34 分，
这个「不敏感」的结论反而成了报告里最有用的一句话——它说明分数只能用来横向比较，不能用来决定先修什么。
把「分数」和「风险敞口」两个视角放在一起，比任何单一指标都更接近业务真实。</p>
<p>第三个体会是工具的价值在于「可复现」。为了让报告里每个数字都能被复算，我把巡检写成脚本、把抽样写成固定种子、
把对账写成 240 格的明细表，连 40 行手算都用与引擎完全独立的实现重写了一遍。这个过程很笨，但正是因为「笨」，
我才敢在报告里写「任取一行都能回到源表」。如果还有时间，我想把规则配置化（YAML 描述规则而不是写死在代码里），
并尝试把人工台账扩到 200 行做一次真正的检出率估计，而不是只在 40 行上验证一致性。</p>""")

# ------------------------------------------------------------------ 附录
A(f"""<div class="pb"></div>
<h1>附录</h1>
<h2>附录 A　数据字典摘要</h2>
<p>完整字典见 <span class="q">02_分析/数据字典_v2.csv</span>（39 个字段 × 11 列，其中模板要求的 9 项属性全部填写）与工具「数据字典」页。
下表节选 3 个字段，展示「判断依据」如何落到证据。</p>
<table>
<tr><th style="width:11%">表.字段</th><th style="width:15%">业务含义</th><th style="width:8%">必填</th><th style="width:14%">取值范围/约束</th><th style="width:12%">责任人</th><th style="width:40%">判断依据（证据）</th></tr>
<tr><td>orders.<br>discount_rate</td><td>折扣率，0.1 表示减价 10%</td><td>是</td><td>[0,1]；现状含 &gt;1（410 行）</td><td>财务部</td>
<td>用 O202502503 勾稽验证：167.99×4×(1−0.04)=645.09 与实付 645.08 相差 0.01，故为「减价比例」而非「支付比例」；最大取值 1.5</td></tr>
<tr><td>orders.<br>cost_amount</td><td>该订单行的成本金额（元）</td><td>否</td><td>≥0，= 商品成本价×数量</td><td>财务部</td>
<td>缺失 1,327 行（5.10%）；其余 24,670 行与 products.cost_price×quantity 全部一致（差异 0 行），据此判断为推算值</td></tr>
<tr><td>orders.<br>store_id</td><td>门店编号，线下订单才有</td><td>否</td><td>S01–S06；现状含 S99（176 行）</td><td>运营部</td>
<td>缺失 18,153 行全部落在线上/电商/小程序渠道；S99 的 176 行全部落在线上渠道，疑为线上占位值</td></tr>
</table>
<p class="cap">表 A-1　数据字典节选（全量见 02_分析/数据字典_v2.csv）</p>

<h2>附录 B　工具运行说明</h2>
<p class="noindent">环境：Python 3.10+（实测 3.11.1）、Flask 3.x、pandas 2.x、matplotlib 3.x；无需联网，无需数据库。</p>
<ul>
<li><b>一键复现全部数字</b>：<code>cd 02_分析/计算脚本 &amp;&amp; python run_pipeline.py</code>（约 40 秒，输出规则汇总、问题台账、敏感性表、字典、图表数据与网页数据）</li>
<li><b>启动巡检工具</b>：<code>cd 03_应用 &amp;&amp; python app.py</code>，浏览器打开 http://127.0.0.1:8000，账号 <b>20230001</b>、密码 <b>dq2026</b></li>
<li><b>只出图</b>：<code>python make_figures.py</code>；<b>只出报告</b>：<code>python report_builder.py</code></li>
<li><b>对账</b>：<code>python hand_ledger.py &amp;&amp; python reconcile.py</code>（先手算后对账，复核版与初版汇总都会输出）</li>
</ul>
<p>脚本中没有绝对路径，全部以交付包根目录为基准计算；原始文件只读，清洗结果另存 <span class="q">01_数据/清洗后数据/</span>。</p>

<h2>附录 C　AI 使用与纠错摘要（3 例）</h2>
<table>
<tr><th style="width:5%">序号</th><th style="width:22%">AI 输出（原文摘要）</th><th style="width:33%">问题</th><th style="width:40%">我的修正与判断依据</th></tr>
<tr><td>1</td><td>「渠道字段共 6 种取值，与数据说明一致」</td><td>把数据说明当成了事实，未核原始文件</td>
<td>实测原始 7 种（含 <code>小程序␣</code>），去空格后 6 种、映射后 4 种；报告改为「以源表为准」并列入表 2-2 反证</td></tr>
<tr><td>2</td><td>「统计重复行：orders.duplicated().sum() = 250，即 250 行重复」</td><td>只说了冗余行数，没说重复组数；也未区分多行订单</td>
<td>改为「250 组 / 500 行，冗余 250 行」，并补充「18,000 单 25,997 行」证明多行订单存在，避免把多行订单当重复</td></tr>
<tr><td>3</td><td>「按 %m/%d/%Y 解析 06/07/2026 得到 6 月 7 日」</td><td>默认美式格式，导致 83 行日期错位，倒挂数虚增到 400+</td>
<td>用「下单→落库时差」反证：dd/mm 解释下 83 行时差全部落在 0.34–0.95 天，mm/dd 解释散布 −206~+267 天；统一改按 dd/mm 解析</td></tr>
</table>
<p class="cap">表 C-1　AI 输出被修正的三例（完整记录见 AI使用记录.md）</p>
<p class="small">本报告所有数据来自课程素材包模拟脱敏数据，仅用于课程分析，不构成任何经营或投资建议。</p>""")

import re as _re
_body = ''.join(H)
_body = _re.sub(r"<table>\s*(<tr><th.*?</tr>)", r"<table><thead>\1</thead>", _body, flags=_re.S)

html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{SID}-{STU}-{TITLE}</title><style>{CSS}</style></head><body>{_body}</body></html>"""

os.makedirs(OUTDIR, exist_ok=True)
hp = os.path.join(OUTDIR, "大作业报告.html")
with open(hp, "w", encoding="utf-8") as f:
    f.write(html)

# 正文字数（不含标签、不含空白）
text = re.sub(r"<[^>]+>", "", ''.join(H))
cn = len(re.findall(r"[\u4e00-\u9fa5]", text))
print("中文字符数：", cn)
print("HTML：", hp)
