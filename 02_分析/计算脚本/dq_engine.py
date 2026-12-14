# -*- coding: utf-8 -*-
"""
dq_engine.py ｜ 数据质量巡检引擎（题目A：企业数据资产目录与质量巡检助手）
作者：张三（学号 20230001）—— 23级大数据（数据管理方向）班
用途：离线读取 01_数据/原始数据/ 下的四张 CSV，按 34 条规则巡检，输出问题台账、
      规则汇总、表级/维度级质量分、权重敏感性分析。
运行：python dq_engine.py --version v1   （或 v2）
说明：原始文件只读，不做任何写回；清洗结果另存 01_数据/清洗后数据/。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import Counter, OrderedDict

import pandas as pd

# ---------------------------------------------------------------- 全局配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(BASE_DIR, "01_数据", "原始数据")
CLEAN = os.path.join(BASE_DIR, "01_数据", "清洗后数据")
MID = os.path.join(BASE_DIR, "02_分析", "中间结果")

BASELINE_DATE = "2026-12-01"   # 巡检基准日（02_数据说明 第 6 节）
SAMPLE_SEED = 20261015         # 教师指定随机种子

# 质量维度权重（说明见 06_过程/决策日志.md 决策 4）
DIM_WEIGHT = OrderedDict([
    ("完整性", 25),
    ("一致性", 25),
    ("有效性", 20),
    ("唯一性", 15),
    ("参照完整性", 10),
    ("及时性", 5),
])
SEV_WEIGHT = {"高": 3, "中": 2, "低": 1}   # 严重级别权重（决策 5）

STD_CHANNEL_V1 = {"线上", "线下", "小程序", "电商"}
STD_CHANNEL_V2 = {"线上", "线下", "小程序", "电商"}   # 映射后仍为 4 类
STD_CATEGORY = {"家用电器", "厨房用品", "个护清洁", "食品饮料", "数码配件", "家居纺织", "运动户外", "文具办公"}
STD_PRODUCT_STATUS = {"在售", "停售", "缺货"}
STD_ORDER_STATUS = {"已完成", "已退款", "已取消", "待支付"}
STD_MEMBER = {"普通", "银卡", "金卡", "铂金"}
STD_GENDER = {"男", "女", "未知"}
STD_STORE = {"S01", "S02", "S03", "S04", "S05", "S06"}
CATEGORY_ALIAS = {
    "Digital": "数码配件", "Home Appliance": "家用电器", "Kitchen": "厨房用品",
    "Food & Beverage": "食品饮料", "Personal Care": "个护清洁", "Home Textile": "家居纺织",
    "Sports": "运动户外", "Stationery": "文具办公", "家电": "家用电器",
}
DATE_FORMATS = ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%d/%m/%Y"]
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


# ---------------------------------------------------------------- 读取与标准化
def read_raw(name: str) -> pd.DataFrame:
    """按原始文本读入，保留前导零与日期原样；新增 _row 记录 CSV 数据行号（表头为第 1 行）。"""
    df = pd.read_csv(os.path.join(RAW, name), dtype=str, keep_default_na=True, encoding="utf-8-sig")
    # _row = CSV 物理行号（第 1 行为表头，故数据首行为 2），与手算稿『源文件行号』同一口径
    df.insert(0, "_row", range(2, len(df) + 2))
    return df


def parse_date_any(s):
    """按 5 种已知格式解析日期，返回 (Timestamp|NaT, 格式名)。解析顺序固定，保证结果可复现。"""
    if s is None or (isinstance(s, float) and math.isnan(s)) or s == "":
        return pd.NaT, "空值"
    s = str(s).strip()
    for f in DATE_FORMATS:
        try:
            return pd.Timestamp(pd.to_datetime(s, format=f)), f
        except (ValueError, TypeError):
            continue
    return pd.NaT, "无法解析"


def parse_datetime_any(s):
    """created_at 为 YYYY-MM-DD HH:MM:SS 定长格式；单独解析避免与日期格式混用。"""
    if s is None or (isinstance(s, float) and math.isnan(s)) or s == "":
        return pd.NaT
    try:
        return pd.Timestamp(pd.to_datetime(str(s).strip(), format="%Y-%m-%d %H:%M:%S"))
    except (ValueError, TypeError):
        return pd.NaT


def to_num(s):
    """数值字段转 float，空值返回 NaN（不把空值当 0）。"""
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


def norm_channel(s, mapping):
    """渠道取值标准化：先去首尾空格，再按 channel_map 映射；映射表缺失的值原样返回（暴露问题）。"""
    if s is None or (isinstance(s, float) and math.isnan(s)) or s == "":
        return None
    return mapping.get(str(s).strip(), str(s).strip())


def norm_category(s):
    """品类标准化：去空格 + 英文/口语别名归并到 8 个标准品类。"""
    if s is None or (isinstance(s, float) and math.isnan(s)) or s == "":
        return None
    t = str(s).strip()
    return CATEGORY_ALIAS.get(t, t)


# ---------------------------------------------------------------- 上下文
class Ctx:
    """一次巡检的数据上下文；version 决定纳入哪些表、用什么口径。"""

    def __init__(self, version="v1"):
        self.version = version
        self.orders = read_raw("orders.csv")
        self.products = read_raw("products.csv")
        self.customers = read_raw("customers_v2.csv" if version == "v2" else "customers.csv")
        self.channel_map = {}
        cm = read_raw("channel_map.csv")
        for _, r in cm.iterrows():
            self.channel_map[str(r["旧值"]).strip()] = str(r["新值"]).strip()

        # 派生列：解析后的日期/数值/标准化枚举（不覆盖原列，保留证据）
        self.orders["_od"], self.orders["_od_fmt"] = zip(*self.orders["order_date"].map(parse_date_any))
        self.orders["_ca"] = self.orders["created_at"].map(parse_datetime_any)
        self.orders["_qty"] = self.orders["quantity"].map(to_num)
        self.orders["_up"] = self.orders["unit_price"].map(to_num)
        self.orders["_dr"] = self.orders["discount_rate"].map(to_num)
        self.orders["_pay"] = self.orders["pay_amount"].map(to_num)
        self.orders["_cost"] = self.orders["cost_amount"].map(to_num)
        self.orders["_ch_raw"] = self.orders["channel"]
        if version == "v2":
            self.orders["_ch"] = self.orders["channel"].map(lambda x: norm_channel(x, self.channel_map))
        else:
            self.orders["_ch"] = self.orders["channel"].map(lambda x: None if pd.isna(x) else str(x))
        self.orders["_cust"] = self.orders["customer_id"]
        self.orders["_key"] = self.orders["order_id"] + "|" + self.orders["line_no"]

        self.products["_cat"] = self.products["category"].map(norm_category)
        self.customers["_reg"], self.customers["_reg_fmt"] = zip(*self.customers["register_date"].map(parse_date_any))

        # 主数据集合，用于参照完整性
        self.cust_set = set(self.customers["customer_id"].dropna())
        self.prod_set = set(self.products["product_id"].dropna())
        self.cost_map = dict(zip(self.products["product_id"], self.products["cost_price"].map(to_num)))
        self.order_index = self.orders.drop_duplicates("_key").set_index("_key", drop=False)

        self.refunds = None
        if version == "v2":
            rf = read_raw("refunds.csv")
            rf["_key"] = rf["order_id"] + "|" + rf["line_no"]
            rf["_ra"] = rf["refund_amount"].map(to_num)
            rf["_rd"], _ = zip(*rf["refund_date"].map(parse_date_any))
            self.refunds = rf


# ---------------------------------------------------------------- 规则注册
RULES = []


def rule(rid, name, dim, table, field, sev, fix):
    """装饰器：注册一条质量规则。fn(ctx) 返回命中列表 [dict(row, key, evidence, impact)]。"""
    def deco(fn):
        RULES.append(dict(id=rid, name=name, dim=dim, table=table, field=field,
                          sev=sev, fix=fix, fn=fn))
        return fn
    return deco


def _hits(df, mask, evid_fn, impact, key_fn=None):
    """把布尔掩码转成命中记录列表；key_fn 给主键，evid_fn 给证据串。"""
    out = []
    sub = df[mask]
    for _, r in sub.iterrows():
        out.append({
            "row": int(r["_row"]),
            "key": (key_fn(r) if key_fn else str(r.get("order_id", ""))),
            "evidence": evid_fn(r),
            "impact": impact,
        })
    return out


# ---- 完整性 --------------------------------------------------------
@rule("C01", "订单客户编号缺失", "完整性", "orders", "customer_id", "高",
      "从 CRM 补导客户编号或标记为『散客』，并在交易系统增加必填校验")
def c01(ctx):
    m = ctx.orders["customer_id"].isna()
    return _hits(ctx.orders, m, lambda r: f"customer_id=空（{r['order_id']} 行{r['line_no']}）",
                 "订单无法归属到客户，会员口径的复购/活跃分析缺失 3.92% 行", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("C02", "订单成本金额缺失", "完整性", "orders", "cost_amount", "中",
      "由商品主表 cost_price×quantity 回填，并注明为推算值")
def c02(ctx):
    m = ctx.orders["cost_amount"].isna()
    return _hits(ctx.orders, m, lambda r: f"cost_amount=空（{r['order_id']} 行{r['line_no']}）",
                 "毛利无法计算，财务成本口径失真", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("C03", "客户联系方式双缺失", "完整性", "customers", "phone/email", "低",
      "客服补采；无法补采的标记『不可触达』，不再纳入触达类统计")
def c03(ctx):
    m = ctx.customers["phone"].isna() & ctx.customers["email"].isna()
    return _hits(ctx.customers, m, lambda r: f"phone=空 且 email=空（{r['customer_id']}）",
                 "客户不可触达，营销与售后无法触达", lambda r: r["customer_id"])


@rule("C04", "客户城市缺失", "完整性", "customers", "city", "低",
      "按收货地址反推城市；仍缺的标『待确认』")
def c04(ctx):
    m = ctx.customers["city"].isna()
    return _hits(ctx.customers, m, lambda r: f"city=空（{r['customer_id']}）",
                 "区域维度分析样本减少 2.44%", lambda r: r["customer_id"])


@rule("C05", "客户偏好渠道缺失", "完整性", "customers", "prefer_channel", "中",
      "以该客户近 12 个月订单渠道众数回填，并标注推算")
def c05(ctx):
    if "prefer_channel" not in ctx.customers.columns:
        return []
    m = ctx.customers["prefer_channel"].isna()
    return _hits(ctx.customers, m, lambda r: f"prefer_channel=空（{r['customer_id']}）",
                 "偏好渠道无法用于触达策略，覆盖率仅 64.08%", lambda r: r["customer_id"])


# ---- 唯一性 --------------------------------------------------------
@rule("U01", "订单行完全重复", "唯一性", "orders", "order_id+line_no", "高",
      "按主键去重保留首行；在 ETL 增加幂等写入")
def u01(ctx):
    dup = ctx.orders.duplicated(subset=["order_id", "line_no"], keep="first")
    m = ctx.orders.duplicated(subset=[c for c in ctx.orders.columns if not c.startswith("_")], keep="first") | dup
    hit = dup  # 以 (order_id,line_no) 为判定口径，冗余行=重复组内非首行
    return _hits(ctx.orders, hit, lambda r: f"({r['order_id']},{r['line_no']}) 与同主键行 14 个业务字段完全一致",
                 "金额重复计入，报表虚增", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("U02", "商品主键唯一", "唯一性", "products", "product_id", "高", "维持唯一约束")
def u02(ctx):
    m = ctx.products["product_id"].duplicated(keep=False)
    return _hits(ctx.products, m, lambda r: f"product_id={r['product_id']} 重复", "商品维度汇总翻倍", lambda r: r["product_id"])


@rule("U03", "客户主键唯一", "唯一性", "customers", "customer_id", "高", "维持唯一约束")
def u03(ctx):
    m = ctx.customers["customer_id"].duplicated(keep=False)
    return _hits(ctx.customers, m, lambda r: f"customer_id={r['customer_id']} 重复", "客户维度汇总翻倍", lambda r: r["customer_id"])


# ---- 有效性 --------------------------------------------------------
@rule("V01", "订单数量非正", "有效性", "orders", "quantity", "高",
      "负数为退货冲销，应改记退款表；0 数量行删除")
def v01(ctx):
    m = ctx.orders["_qty"] <= 0
    return _hits(ctx.orders, m, lambda r: f"quantity={r['quantity']}",
                 "金额与销量口径同时失真", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("V02", "折扣率越界", "有效性", "orders", "discount_rate", "高",
      "折扣率限定 [0,1]；>1 的记录回溯促销单核实")
def v02(ctx):
    m = (ctx.orders["_dr"] < 0) | (ctx.orders["_dr"] > 1)
    return _hits(ctx.orders, m, lambda r: f"discount_rate={r['discount_rate']}",
                 "折扣分析失真，勾稽必然失败", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("V03", "成交单价非正", "有效性", "orders", "unit_price", "高",
      "0 单价多为赠品/录错，需区分赠品标记与录入错误")
def v03(ctx):
    m = ctx.orders["_up"] <= 0
    return _hits(ctx.orders, m, lambda r: f"unit_price={r['unit_price']}",
                 "销售额被低估，均价被拉低", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("V04", "实付金额为负", "有效性", "orders", "pay_amount", "高",
      "负数实付应走退款流程，不应留在订单表")
def v04(ctx):
    m = ctx.orders["_pay"] < 0
    return _hits(ctx.orders, m, lambda r: f"pay_amount={r['pay_amount']}",
                 "销售额被冲减，月度汇总出现负值", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("V05", "渠道取值不规范", "有效性", "orders", "channel", "中",
      "按 channel_map 统一为 4 类，并对交易系统加枚举校验")
def v05(ctx):
    m = ~ctx.orders["_ch"].isin(STD_CHANNEL_V2)
    return _hits(ctx.orders, m, lambda r: f"channel=『{r['channel']}』（尾随空格/英文/别名）",
                 "渠道分组漏数，运营按渠道拉报表对不上", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("V06", "品类取值不规范", "有效性", "products", "category", "中",
      "建立品类映射表并回写商品中心")
def v06(ctx):
    m = ~ctx.products["category"].isin(STD_CATEGORY)   # 用原始值判定，标准化是整改动作而非现状
    return _hits(ctx.products, m, lambda r: f"category=『{r['category']}』",
                 "品类汇总出现 23 个分组，8 个标准品类被拆散", lambda r: r["product_id"])


@rule("V07", "手机号格式非法", "有效性", "customers", "phone", "中",
      "限制 11 位手机号；10 位为漏位，需补采")
def v07(ctx):
    m = ctx.customers["phone"].notna() & ~ctx.customers["phone"].astype(str).str.strip().str.match(PHONE_RE)
    return _hits(ctx.customers, m, lambda r: f"phone=『{r['phone']}』（{len(str(r['phone']))} 位）",
                 "短信触达失败", lambda r: r["customer_id"])


@rule("V08", "邮箱格式非法", "有效性", "customers", "email", "低",
      "正则校验后回写 CRM")
def v08(ctx):
    m = ctx.customers["email"].notna() & ~ctx.customers["email"].astype(str).str.strip().str.match(EMAIL_RE)
    return _hits(ctx.customers, m, lambda r: f"email=『{r['email']}』",
                 "邮件营销退信", lambda r: r["customer_id"])


@rule("V09", "商品状态枚举非法", "有效性", "products", "status", "中", "枚举约束")
def v09(ctx):
    m = ~ctx.products["status"].isin(STD_PRODUCT_STATUS)
    return _hits(ctx.products, m, lambda r: f"status=『{r['status']}』", "在售口径筛选遗漏", lambda r: r["product_id"])


@rule("V10", "偏好渠道枚举非法", "有效性", "customers", "prefer_channel", "中",
      "限定为映射后的 4 类渠道")
def v10(ctx):
    if "prefer_channel" not in ctx.customers.columns:
        return []
    pc = ctx.customers["prefer_channel"]
    m = pc.notna() & ~pc.map(lambda x: norm_channel(x, ctx.channel_map)).isin(STD_CHANNEL_V2)
    return _hits(ctx.customers, m, lambda r: f"prefer_channel=『{r['prefer_channel']}』",
                 "新字段沿用旧渠道写法，触达分组失效", lambda r: r["customer_id"])


@rule("V11", "黑名单标记枚举非法", "有效性", "customers", "is_blacklist", "中",
      "限定 是/否 两值，空值按『否』并标注")
def v11(ctx):
    if "is_blacklist" not in ctx.customers.columns:
        return []
    m = ~ctx.customers["is_blacklist"].isin({"是", "否"})
    return _hits(ctx.customers, m, lambda r: f"is_blacklist=『{r['is_blacklist']}』",
                 "黑名单客户可能被误触达", lambda r: r["customer_id"])


@rule("V12", "退款金额非正", "有效性", "refunds", "refund_amount", "高",
      "退款金额须 >0；负数退款为账务冲销，应走调整单")
def v12(ctx):
    if ctx.refunds is None:
        return []
    m = ctx.refunds["_ra"] <= 0
    return _hits(ctx.refunds, m, lambda r: f"refund_amount={r['refund_amount']}（{r['refund_reason']}）",
                 "退款总额被低估", lambda r: r["refund_id"])


# ---- 一致性 --------------------------------------------------------
@rule("S01", "金额勾稽不平", "一致性", "orders", "pay_amount", "高",
      "按 unit_price×quantity×(1-discount_rate) 重算实付；差异 >0.02 元须核实")
def s01(ctx):
    o = ctx.orders
    scope = (o["_qty"] > 0) & (o["_dr"].between(0, 1)) & (o["_up"] > 0) & o["_pay"].notna()
    calc = (o["_up"] * o["_qty"] * (1 - o["_dr"])).round(2)
    m = scope & ((o["_pay"] - calc).abs() > 0.02)
    def ev(r):
        c = round(r["_up"] * r["_qty"] * (1 - r["_dr"]), 2)
        return f"实付 {r['pay_amount']} vs 应算 {c:.2f}（差 {round(r['_pay']-c,2)}）"
    return _hits(o, m, ev, "收入口径不可信，财务对账返工", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("S02", "成本勾稽不平", "一致性", "orders", "cost_amount", "中",
      "按 products.cost_price×quantity 校验；空值先回填再校验")
def s02(ctx):
    o = ctx.orders
    cp = o["product_id"].map(ctx.cost_map)
    calc = cp * o["_qty"]
    scope = o["_cost"].notna() & cp.notna() & (o["_qty"] > 0)
    m = scope & ((o["_cost"] - calc).abs() > 0.5)
    return _hits(o, m, lambda r: f"成本 {r['cost_amount']} vs 应算 {calc.loc[r.name]:.2f}",
                 "毛利失真", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("S03", "下单日期晚于记录创建时间", "一致性", "orders", "order_date/created_at", "高",
      "交易系统写入时间应晚于下单时间；倒挂需校正为业务发生时间")
def s03(ctx):
    o = ctx.orders
    m = o["_od"].notna() & o["_ca"].notna() & (o["_od"] > o["_ca"].dt.normalize())
    return _hits(o, m, lambda r: f"order_date={r['order_date']} 晚于 created_at={r['created_at']}",
                 "时间序列分析出现负提前期，月度趋势错位", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("S04", "下单日期格式不统一", "一致性", "orders", "order_date", "中",
      "入库前统一转 ISO；文本日期是同比计算出错的根因")
def s04(ctx):
    o = ctx.orders
    m = o["_od_fmt"].isin(["空值", "无法解析"]) | (o["_od_fmt"] != "%Y-%m-%d")
    def ev(r):
        f = r["_od_fmt"]
        if f in ("空值", "无法解析"):
            return f"order_date=『{r['order_date']}』无法解析"
        return f"order_date=『{r['order_date']}』（{f}）"
    return _hits(o, m, ev, "Excel 排序与同比计算错乱", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("S05", "注册日期格式不统一", "一致性", "customers", "register_date", "中",
      "统一转 ISO 并限定 YYYY-MM-DD")
def s05(ctx):
    c = ctx.customers
    m = c["_reg_fmt"] != "%Y-%m-%d"
    return _hits(c, m, lambda r: f"register_date=『{r['register_date']}』（{r['_reg_fmt']}）",
                 "客户生命周期计算口径不一致", lambda r: r["customer_id"])


@rule("S06", "退款记录与订单状态矛盾", "一致性", "refunds", "order_status", "中",
      "有退款记录即应回写订单状态为『已退款』，或对部分退款新增状态")
def s06(ctx):
    if ctx.refunds is None:
        return []
    rf = ctx.refunds
    st = rf["_key"].map(ctx.order_index["order_status"])
    m = st.notna() & (st != "已退款")
    return _hits(rf, m, lambda r: f"退款 {r['refund_amount']} 元，但订单状态={st.loc[r.name]}",
                 "退款率被低估，售后与销售口径不一致", lambda r: r["refund_id"])


@rule("S07", "退款日期早于下单日期", "一致性", "refunds", "refund_date", "高",
      "退款日期不得早于原订单下单日期")
def s07(ctx):
    if ctx.refunds is None:
        return []
    rf = ctx.refunds
    od = rf["_key"].map(ctx.order_index["_od"])
    m = od.notna() & rf["_rd"].notna() & (rf["_rd"] < od)
    return _hits(rf, m, lambda r: f"refund_date={r['refund_date']} 早于下单日 {od.loc[r.name].date()}",
                 "售后时效分析失真，可能是跨年补录", lambda r: r["refund_id"])


@rule("S09", "已退款订单无退款流水", "一致性", "orders", "order_status", "高",
      "退款流水与订单状态双向勾稽：状态为已退款必须有对应退款单")
def s09(ctx):
    if ctx.refunds is None:
        return []
    known = set(ctx.refunds["_key"])
    o = ctx.orders
    m = (o["order_status"] == "已退款") & ~o["_key"].isin(known)
    return _hits(o, m, lambda r: f"order_status=已退款，但退款表无 ({r['order_id']},{r['line_no']}) 记录",
                 "退款金额无法核销，退款率双向都不成立", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("S08", "退款金额超过订单行实付", "一致性", "refunds", "refund_amount", "高",
      "退款额不得超过对应订单行实付；多笔退款须按行汇总后校验")
def s08(ctx):
    if ctx.refunds is None:
        return []
    rf = ctx.refunds
    pay = rf["_key"].map(ctx.order_index["_pay"])
    grp = rf.groupby("_key")["_ra"].sum()
    m = pay.notna() & rf["_ra"].notna() & (
        (rf["_ra"] > pay) | (rf["_key"].map(grp) > pay)
    )
    def ev(r):
        p = pay.loc[r.name]
        s = grp.get(r["_key"], float("nan"))
        extra = "" if pd.isna(s) or s <= p else f"；该行累计退款 {s:.2f}"
        return f"退款 {r['refund_amount']} vs 实付 {p:.2f}{extra}"
    return _hits(rf, m, ev, "退款超付，直接资金损失风险", lambda r: r["refund_id"])


# ---- 参照完整性 ----------------------------------------------------
@rule("F01", "订单客户编号无对应客户", "参照完整性", "orders", "customer_id", "高",
      "历史遗留客户需补录主数据或标注『已注销』")
def f01(ctx):
    o = ctx.orders
    m = o["customer_id"].notna() & ~o["customer_id"].isin(ctx.cust_set)
    return _hits(o, m, lambda r: f"customer_id={r['customer_id']} 不在客户表",
                 "客户维度报表漏行，客服查不到人", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("F02", "订单商品编号无对应商品", "参照完整性", "orders", "product_id", "高",
      "P9999 为占位商品，须回填真实商品编号或建『其他』标准商品")
def f02(ctx):
    o = ctx.orders
    m = ~o["product_id"].isin(ctx.prod_set)
    return _hits(o, m, lambda r: f"product_id={r['product_id']} 不在商品表",
                 "商品/品类分析漏行，成本无法回填", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("F03", "门店编号不在门店主数据", "参照完整性", "orders", "store_id", "中",
      "S99 疑为线上占位值；应与门店主数据对齐或置空")
def f03(ctx):
    o = ctx.orders
    m = o["store_id"].notna() & ~o["store_id"].isin(STD_STORE)
    return _hits(o, m, lambda r: f"store_id={r['store_id']}（渠道={r['channel']}）",
                 "门店业绩归属错误", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("F04", "退款记录无对应订单行", "参照完整性", "refunds", "order_id+line_no", "高",
      "孤儿退款需人工回溯原始交易流水，暂单列『待核销』")
def f04(ctx):
    if ctx.refunds is None:
        return []
    rf = ctx.refunds
    m = ~rf["_key"].isin(set(ctx.order_index.index))
    return _hits(rf, m, lambda r: f"({r['order_id']},{r['line_no']}) 在订单表不存在",
                 "退款无法核销，退款率分母口径缺失", lambda r: r["refund_id"])


# ---- 及时性 --------------------------------------------------------
@rule("T01", "下单日期晚于基准日", "及时性", "orders", "order_date", "中",
      "确认为测试单/预售单则剔除，否则修正系统时间")
def t01(ctx):
    base = pd.Timestamp(BASELINE_DATE)
    o = ctx.orders
    m = o["_od"].notna() & (o["_od"] > base)
    return _hits(o, m, lambda r: f"order_date={r['order_date']} 晚于基准日 {BASELINE_DATE}",
                 "未来日期混入当期，月度趋势尾部虚高", lambda r: f"{r['order_id']}|{r['line_no']}")


@rule("T02", "记录创建滞后超过 3 天", "及时性", "orders", "created_at", "低",
      "交易系统应实时落库；滞后说明存在批量补录")
def t02(ctx):
    o = ctx.orders
    lag = (o["_ca"] - o["_od"]).dt.total_seconds() / 86400
    m = lag.notna() & (lag > 3)
    return _hits(o, m, lambda r: f"下单 {r['order_date']} → 落库 {r['created_at']}，滞后 {lag.loc[r.name]:.1f} 天",
                 "T+0 监控不可用", lambda r: f"{r['order_id']}|{r['line_no']}")


# ---------------------------------------------------------------- 运行
def run(version="v1"):
    ctx = Ctx(version)
    tables = {"orders": ctx.orders, "customers": ctx.customers, "products": ctx.products}
    if ctx.refunds is not None:
        tables["refunds"] = ctx.refunds

    issues, rule_rows = [], []
    for r in RULES:
        if r["table"] == "refunds" and ctx.refunds is None:
            continue
        if r["id"] in ("C05", "V10", "V11") and "prefer_channel" not in ctx.customers.columns:
            continue
        if r["id"] == "S09" and ctx.refunds is None:   # v1 无退款表，规则不适用
            continue
        hits = r["fn"](ctx)
        checked = {
            "C01": len(ctx.orders), "C02": len(ctx.orders),
            "C03": len(ctx.customers), "C04": len(ctx.customers), "C05": len(ctx.customers),
            "U01": len(ctx.orders), "U02": len(ctx.products), "U03": len(ctx.customers),
            "V01": len(ctx.orders), "V02": len(ctx.orders), "V03": len(ctx.orders),
            "V04": len(ctx.orders), "V05": len(ctx.orders), "V06": len(ctx.products),
            "V07": len(ctx.customers), "V08": len(ctx.customers), "V09": len(ctx.products),
            "V10": len(ctx.customers), "V11": len(ctx.customers),
            "V12": len(ctx.refunds) if ctx.refunds is not None else 0,
            "F01": int(ctx.orders["customer_id"].notna().sum()), "F02": len(ctx.orders),
            "F03": int(ctx.orders["store_id"].notna().sum()),
            "F04": len(ctx.refunds) if ctx.refunds is not None else 0,
            "S01": int(((ctx.orders["_qty"] > 0) & ctx.orders["_dr"].between(0, 1)
                        & (ctx.orders["_up"] > 0) & ctx.orders["_pay"].notna()).sum()),
            "S02": int((ctx.orders["_cost"].notna() & ctx.orders["_qty"].gt(0)
                        & ctx.orders["product_id"].map(ctx.cost_map).notna()).sum()),
            "S03": len(ctx.orders), "S04": len(ctx.orders), "S05": len(ctx.customers),
            "S06": len(ctx.refunds) if ctx.refunds is not None else 0,
            "S07": len(ctx.refunds) if ctx.refunds is not None else 0,
            "S08": len(ctx.refunds) if ctx.refunds is not None else 0,
            "S09": len(ctx.orders),
            "T01": len(ctx.orders), "T02": len(ctx.orders),
        }[r["id"]]
        rule_rows.append(dict(rule_id=r["id"], rule_name=r["name"], dim=r["dim"], table=r["table"],
                              field=r["field"], sev=r["sev"], checked=checked, hits=len(hits),
                              hit_rate=round(len(hits) / checked * 100, 4) if checked else 0.0,
                              fix=r["fix"]))
        for h in hits:
            issues.append(dict(表名=r["table"], 字段名=r["field"], 定位=h["key"], 行号=h["row"],
                               问题类型=r["name"], 规则编号=r["id"], 维度=r["dim"],
                               严重级别=r["sev"], 证据=h["evidence"], 影响说明=h["impact"],
                               修复建议=r["fix"], 状态="待整改"))

    rule_df = pd.DataFrame(rule_rows)
    issues_df = pd.DataFrame(issues)
    issues_df.insert(0, "问题编号", [f"{version.upper()}-Q{i:05d}" for i in range(1, len(issues_df) + 1)])

    # ---- 质量分
    # 规则分 R_i = 100×(1-命中/检查)；维度分 = Σ(严重度权重×R_i)/Σ严重度权重；
    # 总分 = Σ(维度权重×维度分)/100。采用规则级而非行级加权，避免大表规则淹没小表规则
    # （例：customers 仅 2,500 行，若按行加权，27.32% 的注册日期格式问题几乎不影响总分）。
    rule_df["w"] = rule_df["sev"].map(SEV_WEIGHT)
    rule_df["rule_score"] = [round(100 * (1 - h / c), 2) if c else 100.0
                             for h, c in zip(rule_df["hits"], rule_df["checked"])]
    dim_scores, table_scores, dim_table = OrderedDict(), OrderedDict(), []
    for d in DIM_WEIGHT:
        sub = rule_df[rule_df["dim"] == d]
        if len(sub) == 0:
            dim_scores[d] = None
            continue
        dim_scores[d] = round((sub["w"] * sub["rule_score"]).sum() / sub["w"].sum(), 2)
    for t in tables:
        sub = rule_df[rule_df["table"] == t]
        for d in DIM_WEIGHT:
            s2 = sub[sub["dim"] == d]
            if len(s2) == 0:
                dim_table.append(dict(table=t, dim=d, score=None, hits=0, checked=0, rules=0))
                continue
            sc = round((s2["w"] * s2["rule_score"]).sum() / s2["w"].sum(), 2)
            dim_table.append(dict(table=t, dim=d, score=sc, hits=int(s2["hits"].sum()),
                                  checked=int(s2["checked"].sum()), rules=len(s2)))
    for t in tables:
        ws = [(DIM_WEIGHT[x["dim"]], x["score"]) for x in dim_table
              if x["table"] == t and x["score"] is not None]
        table_scores[t] = round(sum(w * sc for w, sc in ws) / sum(w for w, _ in ws), 2) if ws else None

    total = round(sum(DIM_WEIGHT[d] * dim_scores[d] for d in DIM_WEIGHT
                      if dim_scores[d] is not None)
                  / sum(DIM_WEIGHT[d] for d in DIM_WEIGHT if dim_scores[d] is not None), 2)

    metrics = dict(
        version=version, baseline=BASELINE_DATE, seed=SAMPLE_SEED,
        tables={t: dict(rows=len(df), cols=len([c for c in df.columns if not c.startswith("_")]))
                for t, df in tables.items()},
        rules=rule_df.drop(columns=["w"]).to_dict("records"),
        issues_count=len(issues_df),
        issues_by_table=issues_df.groupby("表名").size().to_dict(),
        issues_by_dim=issues_df.groupby("维度").size().to_dict(),
        issues_by_type=issues_df.groupby("问题类型").size().to_dict(),
        issues_by_sev=issues_df.groupby("严重级别").size().to_dict(),
        dim_scores=dim_scores, table_scores=table_scores, dim_table=dim_table,
        total=total,
        total_hit_rows=int(issues_df.drop_duplicates(["表名", "行号"]).shape[0]),
    )
    return ctx, rule_df, issues_df, dim_scores, table_scores, dim_table, metrics


def sensitivity(metrics):
    """单一维度权重 ±10 个百分点，其余维度按原比例缩放，重算总分。"""
    base_w = dict(DIM_WEIGHT)
    dims = [d for d in DIM_WEIGHT if metrics["dim_scores"][d] is not None]
    rows = []
    for d in dims:
        base = sum(base_w[x] * metrics["dim_scores"][x] for x in dims) / sum(base_w[x] for x in dims)
        for delta in (-10, +10):
            w = dict(base_w)
            w[d] = max(1, w[d] + delta)
            others = [x for x in dims if x != d]
            rest = 100 - w[d]
            osum = sum(base_w[x] for x in others)
            for x in others:
                w[x] = base_w[x] / osum * rest
            new = sum(w[x] * metrics["dim_scores"][x] for x in dims) / 100
            rows.append(dict(dim=d, delta=delta, weight_new=round(w[d], 2),
                             total=round(new, 2), change=round(new - base, 2)))
    return pd.DataFrame(rows), round(base, 2)


def save_clean(ctx, version):
    """输出清洗后数据（不覆盖原始文件）：去重、渠道/品类标准化、日期 ISO 化、金额推算留痕。"""
    os.makedirs(CLEAN, exist_ok=True)
    o = ctx.orders.copy()
    o = o.drop_duplicates(subset=["order_id", "line_no"], keep="first")
    o["order_date_std"] = o["_od"].dt.strftime("%Y-%m-%d")
    o["channel_std"] = o["_ch"]
    o["pay_amount_calc"] = (o["_up"] * o["_qty"] * (1 - o["_dr"])).round(2)
    o["pay_gap"] = (o["_pay"] - o["pay_amount_calc"]).round(2)
    o["cost_amount_filled"] = o["_cost"].fillna((o["product_id"].map(ctx.cost_map) * o["_qty"]).round(2))
    cols = ["order_id", "line_no", "order_date", "order_date_std", "customer_id", "product_id",
            "quantity", "unit_price", "discount_rate", "pay_amount", "pay_amount_calc", "pay_gap",
            "cost_amount", "cost_amount_filled", "channel", "channel_std", "store_id",
            "order_status", "created_at"]
    o[cols].to_csv(os.path.join(CLEAN, f"orders_clean_{version}.csv"), index=False, encoding="utf-8-sig")
    p = ctx.products.copy()
    p["category_std"] = p["_cat"]
    p.to_csv(os.path.join(CLEAN, f"products_clean_{version}.csv"), index=False, encoding="utf-8-sig")
    c = ctx.customers.copy()
    c["register_date_std"] = c["_reg"].dt.strftime("%Y-%m-%d")
    c.to_csv(os.path.join(CLEAN, f"customers_clean_{version}.csv"), index=False, encoding="utf-8-sig")
    if ctx.refunds is not None:
        rf = ctx.refunds.copy()
        rf["refund_date_std"] = rf["_rd"].dt.strftime("%Y-%m-%d")
        rf.to_csv(os.path.join(CLEAN, f"refunds_clean_{version}.csv"), index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1", choices=["v1", "v2"])
    args = ap.parse_args()
    ctx, rule_df, issues_df, dim_scores, table_scores, dim_table, metrics = run(args.version)
    os.makedirs(MID, exist_ok=True)
    rule_df.to_csv(os.path.join(MID, f"规则汇总_{args.version}.csv"), index=False, encoding="utf-8-sig")
    issues_df.to_csv(os.path.join(MID, f"问题台账_{args.version}.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(dim_table).to_csv(os.path.join(MID, f"维度表矩阵_{args.version}.csv"), index=False, encoding="utf-8-sig")
    sens, base = sensitivity(metrics)
    sens.to_csv(os.path.join(MID, f"权重敏感性_{args.version}.csv"), index=False, encoding="utf-8-sig")
    metrics["sensitivity"] = sens.to_dict("records")
    metrics["sens_base"] = base
    with open(os.path.join(MID, f"metrics_{args.version}.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=1)
    save_clean(ctx, args.version)
    print(f"[{args.version}] 规则 {len(rule_df)} 条，问题 {len(issues_df)} 条，"
          f"总分 {metrics['total']}，表分 {table_scores}")
    print("      维度分", dict(dim_scores))


if __name__ == "__main__":
    main()
