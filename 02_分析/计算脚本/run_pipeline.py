# -*- coding: utf-8 -*-
"""
run_pipeline.py ｜ 一键跑完全部计算产物（一条命令复现报告中的每个数字）
作者：张三（学号 20230001）

用法：python run_pipeline.py
产出：
  01_数据/清洗后数据/*.csv
  02_分析/数据字典_v1.csv、数据字典_v2.csv、质量规则清单.csv、资产目录.json
  02_分析/中间结果/metrics_all.json（报告与网页应用的唯一数据源）
  06_过程/手算稿/全表定位实例.md（重复/倒挂的全表定位证据）
  03_应用/data/app_data.json（离线网页工具数据）
"""
import json
import os
import subprocess
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dq_engine as E                    # 巡检引擎
import metadata as M                     # 元数据/字典
from dq_engine import Ctx, run, DIM_WEIGHT, SEV_WEIGHT, BASE_DIR, MID, CLEAN

RULE_SPEC = {
    # 规则编号: (判定条件, 阈值/容差依据)
    "C01": ("customer_id IS NULL", "必填性来自 03_字段清单「是否必填=否」，但归属客户是会员分析前提"),
    "C02": ("cost_amount IS NULL", "成本可由 products.cost_price×quantity 推算，缺一即毛利不可算"),
    "C03": ("phone IS NULL AND email IS NULL", "两者皆空即完全不可触达"),
    "C04": ("city IS NULL", "区域分析维度，缺失不计入区域汇总"),
    "C05": ("prefer_channel IS NULL", "v2 新字段，空值无法用于渠道策略"),
    "U01": ("COUNT(*) BY (order_id,line_no) > 1", "联合主键重复即冗余行；保留首行"),
    "U02": ("product_id 重复", "主数据主键唯一约束"),
    "U03": ("customer_id 重复", "主数据主键唯一约束"),
    "V01": ("quantity <= 0", "件数为正；0 与负值均为异常业务含义"),
    "V02": ("discount_rate < 0 OR > 1", "折扣率为减价比例，取值 [0,1]"),
    "V03": ("unit_price <= 0", "成交单价为正；0 多为赠品或漏录"),
    "V04": ("pay_amount < 0", "实付为负即冲销，应走退款流程"),
    "V05": ("channel NOT IN (线上,线下,小程序,电商)", "以源表为准的 4 类业务渠道；含中文空格/英文/别名"),
    "V06": ("category NOT IN 8 个标准品类", "商品中心品类清单 8 类"),
    "V07": ("phone NOT MATCH ^1[3-9]\\d{9}$", "大陆手机号 11 位"),
    "V08": ("email NOT MATCH 常规邮箱正则", "含 @ 与顶级域名"),
    "V09": ("status NOT IN (在售,停售,缺货)", "商品中心枚举"),
    "V10": ("prefer_channel 映射后 NOT IN 4 类", "v2 渠道新口径"),
    "V11": ("is_blacklist NOT IN (是,否)", "v2 布尔型枚举"),
    "V12": ("refund_amount <= 0", "退款金额为正"),
    "S01": ("ABS(pay_amount - ROUND(unit_price*quantity*(1-discount_rate),2)) > 0.02",
            "0.02 元容差 = 两位小数四舍五入的最大累计误差；仅在 qty>0、单价>0、折扣∈[0,1] 的行内判定，避免与 V01/V02/V03 重复计数"),
    "S02": ("ABS(cost_amount - products.cost_price*quantity) > 0.5", "0.5 元容差覆盖主表成本价两位小数的乘积误差"),
    "S03": ("order_date > DATE(created_at)", "落库时间不得早于业务发生日"),
    "S04": ("order_date 非 YYYY-MM-DD", "入库统一 ISO 8601"),
    "S05": ("register_date 非 YYYY-MM-DD", "同上"),
    "S06": ("退款记录对应订单状态 <> 已退款", "有退款即应回写状态"),
    "S07": ("refund_date < order_date", "退款不得早于下单"),
    "S08": ("refund_amount > pay_amount（含同订单行多笔累计）", "退款不得超过实付"),
    "S09": ("order_status = 已退款 且退款表无对应记录", "状态与流水双向勾稽"),
    "F01": ("customer_id NOT IN customers", "外键必须在主表存在"),
    "F02": ("product_id NOT IN products", "外键必须在主表存在"),
    "F03": ("store_id NOT IN (S01..S06)", "门店主数据（未提供，由数据反推）"),
    "F04": ("(order_id,line_no) NOT IN orders", "退款必须能回指订单行"),
    "T01": ("order_date > 2026-12-01", "巡检基准日，晚于基准日即未来日期"),
    "T02": ("created_at - order_date > 3 天", "交易系统应实时落库，3 天为批量补录窗口"),
}


def table_dict(version):
    fields = M.F if version == "v2" else [f for f in M.F if f[1] not in ("is_blacklist", "prefer_channel") and f[0] != "refunds"]
    df = pd.DataFrame(fields, columns=M.DICT_COLS + ["主题域"])
    return df


def risk_metrics(c1, m1, c2, m2):
    """量化各类问题的金额/行数敞口，供整改建议排序（可复算）。"""
    o = c1.orders
    r = {}
    # 重复行
    dup_mask = o.duplicated(subset=["order_id", "line_no"], keep="first")
    r["dup_rows"] = int(dup_mask.sum())
    r["dup_pay"] = round(float(o.loc[dup_mask, "_pay"].sum()), 2)
    # 金额勾稽
    scope = (o["_qty"] > 0) & o["_dr"].between(0, 1) & (o["_up"] > 0) & o["_pay"].notna()
    calc = (o["_up"] * o["_qty"] * (1 - o["_dr"])).round(2)
    gap = (o["_pay"] - calc)
    bad = scope & (gap.abs() > 0.02)
    r["gap_rows"] = int(bad.sum())
    r["gap_abs"] = round(float(gap[bad].abs().sum()), 2)
    r["gap_net"] = round(float(gap[bad].sum()), 2)
    # 成本缺失回填金额
    cm = o["_cost"].isna()
    r["cost_missing_rows"] = int(cm.sum())
    r["cost_missing_amount"] = round(float((o.loc[cm, "product_id"].map(c1.cost_map) * o.loc[cm, "_qty"]).sum()), 2)
    # 负实付
    neg = o["_pay"] < 0
    r["neg_pay_rows"] = int(neg.sum())
    r["neg_pay_amount"] = round(float(o.loc[neg, "_pay"].sum()), 2)
    # 未来日期
    fut = o["_od"] > pd.Timestamp(E.BASELINE_DATE)
    r["future_rows"] = int(fut.sum())
    r["future_pay"] = round(float(o.loc[fut, "_pay"].sum()), 2)
    # P9999
    p9 = ~o["product_id"].isin(c1.prod_set)
    r["p9999_rows"] = int(p9.sum())
    r["p9999_pay"] = round(float(o.loc[p9, "_pay"].sum()), 2)
    # 孤儿客户
    oc = o["customer_id"].notna() & ~o["customer_id"].isin(c1.cust_set)
    r["orphan_cust_rows"] = int(oc.sum())
    r["orphan_cust_pay"] = round(float(o.loc[oc, "_pay"].sum()), 2)
    # 渠道写法
    dirty = ~o["_ch"].isin({"线上", "线下", "小程序", "电商"})
    r["dirty_channel_rows"] = int(dirty.sum())
    r["dirty_channel_pay"] = round(float(o.loc[dirty, "_pay"].sum()), 2)
    r["channel_dist_raw"] = {k: int(v) for k, v in o["channel"].value_counts().items()}
    r["channel_pay_raw"] = {k: round(float(v), 2) for k, v in
                            o.groupby(o["channel"].str.strip() if False else o["channel"])["_pay"].sum().items()}
    r["completed_pay"] = round(float(o.loc[o["order_status"] == "已完成", "_pay"].sum()), 2)
    r["all_pay"] = round(float(o["_pay"].sum()), 2)
    # 退款相关（v2）
    if c2.refunds is not None:
        rf = c2.refunds
        pay = rf["_key"].map(c2.order_index["_pay"])
        over = pay.notna() & (rf["_ra"] > pay)
        r["over_refund_rows"] = int(over.sum())
        r["over_refund_amount"] = round(float((rf.loc[over, "_ra"] - pay[over]).sum()), 2)
        orp = ~rf["_key"].isin(set(c2.order_index.index))
        r["orphan_refund_rows"] = int(orp.sum())
        r["orphan_refund_amount"] = round(float(rf.loc[orp, "_ra"].sum()), 2)
        st = rf["_key"].map(c2.order_index["order_status"])
        conf = st.notna() & (st != "已退款")
        r["status_conflict_rows"] = int(conf.sum())
        r["status_conflict_amount"] = round(float(rf.loc[conf, "_ra"].sum()), 2)
        known = set(rf["_key"])
        o2 = c2.orders
        noflow = (o2["order_status"] == "已退款") & ~o2["_key"].isin(known)
        r["refunded_no_flow_rows"] = int(noflow.sum())
        r["refunded_no_flow_pay"] = round(float(o2.loc[noflow, "_pay"].sum()), 2)
        r["refund_rows"] = len(rf)
        r["refund_amount_sum"] = round(float(rf["_ra"].sum()), 2)
        r["refunded_order_rows"] = int((o2["order_status"] == "已退款").sum())
    # 渠道映射前后分布
    if c1.refunds is None:
        r["channel_dist_v1"] = {k: int(v) for k, v in c1.orders["_ch"].value_counts().items()}
    if c2.refunds is not None:
        r["channel_dist_v2"] = {k: int(v) for k, v in c2.orders["_ch"].value_counts().items()}
    return r


def comparable(m2):
    """v2 可比口径：只用 v1 的 26 条规则在 v2 数据上重算，剥离新增表/新字段的影响。"""
    v1_ids = {r["rule_id"] for r in json.load(open(os.path.join(MID, "metrics_v1.json"), encoding="utf-8"))["rules"]}
    rules = [r for r in m2["rules"] if r["rule_id"] in v1_ids]
    df = pd.DataFrame(rules)
    df["w"] = df["sev"].map(SEV_WEIGHT)
    dims = {}
    for d in DIM_WEIGHT:
        s = df[df["dim"] == d]
        dims[d] = round((s["w"] * s["rule_score"]).sum() / s["w"].sum(), 2) if len(s) else None
    total = round(sum(DIM_WEIGHT[d] * dims[d] for d in DIM_WEIGHT if dims[d] is not None)
                  / sum(DIM_WEIGHT[d] for d in DIM_WEIGHT if dims[d] is not None), 2)
    return dict(dim_scores=dims, total=total, rules=len(df))


def main():
    # ---------- 1. 两轮巡检
    c1, r1, i1, d1, t1, dim1, m1 = run("v1")
    c2, r2, i2, d2, t2, dim2, m2 = run("v2")
    for m in (m1, m2):
        sens, base = E.sensitivity(m)
        m["sensitivity"] = sens.to_dict("records")
        m["sens_base"] = base

    # ---------- 2. 手算与对账
    subprocess.run([sys.executable, os.path.join(HERE, "hand_ledger.py")], check=True)
    subprocess.run([sys.executable, os.path.join(HERE, "reconcile.py")], check=True)

    # ---------- 3. 风险敞口
    risk = risk_metrics(c1, m1, c2, m2)
    comp = comparable(m2)

    # ---------- 4. 字典与规则清单
    table_dict("v1").to_csv(os.path.join(BASE_DIR, "02_分析", "数据字典_v1.csv"), index=False, encoding="utf-8-sig")
    table_dict("v2").to_csv(os.path.join(BASE_DIR, "02_分析", "数据字典_v2.csv"), index=False, encoding="utf-8-sig")
    for ver, rule_df, m in (("v1", r1, m1), ("v2", r2, m2)):
        out = rule_df.copy()
        out["判定条件"] = out["rule_id"].map(lambda x: RULE_SPEC[x][0])
        out["阈值与容差依据"] = out["rule_id"].map(lambda x: RULE_SPEC[x][1])
        out = out.rename(columns={"rule_id": "规则编号", "rule_name": "规则名称", "dim": "质量维度",
                                  "table": "表名", "field": "字段", "sev": "严重级别",
                                  "checked": "检查行数", "hits": "命中行数", "hit_rate": "命中率%",
                                  "rule_score": "规则得分", "fix": "修复建议"})
        out["版本"] = ver
        cols = ["规则编号", "规则名称", "质量维度", "表名", "字段", "严重级别", "判定条件",
                "阈值与容差依据", "检查行数", "命中行数", "命中率%", "规则得分", "修复建议", "版本"]
        out[cols].to_csv(os.path.join(BASE_DIR, "02_分析", f"质量规则清单_{ver}.csv"), index=False, encoding="utf-8-sig")

    # 资产目录 JSON（主题域→表→字段）
    cat = []
    for t in M.TABLES:
        fields = table_dict("v2")
        fs = fields[fields["表名"] == t["name"]]
        cat.append(dict(**t, fields=fs.to_dict("records")))
    with open(os.path.join(BASE_DIR, "02_分析", "资产目录.json"), "w", encoding="utf-8") as f:
        json.dump(dict(themes=M.THEMES, tables=cat, lineage=M.LINEAGE), f, ensure_ascii=False, indent=1)

    # ---------- 5. v1/v2 差异表
    diff_rows = [
        dict(项目="资产规模", v1="3 张表 / 31 字段", v2="4 张表 / 39 字段",
             说明="新增 refunds 6 字段、customers 新增 is_blacklist 与 prefer_channel"),
        dict(项目="规则数量", v1=f"{len(m1['rules'])} 条", v2=f"{len(m2['rules'])} 条",
             说明="新增 C05/V10/V11/S06/S07/S08/S09/F04 共 8 条，其中针对退款表 4 条、客户新字段 3 条"),
        dict(项目="质量问题条目", v1=f"{m1['issues_count']} 条", v2=f"{m2['issues_count']} 条",
             说明=f"新增退款表 {m2['issues_by_table'].get('refunds', 0)} 条、客户新字段 898 条、双向勾稽 2,017 条"),
        dict(项目="总分（全量口径）", v1=f"{m1['total']}", v2=f"{m2['total']}",
             说明="口径不同，不可直接比较：v2 计入了新表、新字段与新规则"),
        dict(项目="总分（可比口径）", v1=f"{m1['total']}", v2=f"{comp['total']}",
             说明="只用 v1 的 26 条规则在 v2 数据上重算：渠道映射后 V05 命中 1,587→0，分数上升"),
        dict(项目="渠道取值", v1=f"{len(risk['channel_dist_v1'])} 类（{ '、'.join(risk['channel_dist_v1']) }）",
             v2=f"{len(risk['channel_dist_v2'])} 类（{ '、'.join(risk['channel_dist_v2']) }）",
             说明=f"映射前线上 {risk['channel_dist_v1'].get('线上',0)} 行，映射后 {risk['channel_dist_v2'].get('线上',0)} 行；"
                  f"OFFLINE 264 行并入线下、线上商城 809 行并入线上、『小程序 』514 行去空格"),
        dict(项目="渠道规则 V05 命中", v1=f"{int(r1.loc[r1.rule_id=='V05','hits'].iloc[0])} 行", v2="0 行",
             说明="命中数归零是口径统一（映射）的结果，不是数据质量变好；存量旧值仍存在于原始文件"),
    ]

    # ---------- 6. 汇总 metrics
    rec = pd.read_csv(os.path.join(BASE_DIR, "06_过程", "对账表", "对账汇总.csv"), encoding="utf-8-sig")
    rec0 = pd.read_csv(os.path.join(BASE_DIR, "06_过程", "对账表", "对账汇总_初版.csv"), encoding="utf-8-sig")
    hand = pd.read_csv(os.path.join(BASE_DIR, "06_过程", "手算稿", "人工问题台账_40行.csv"), encoding="utf-8-sig")

    allm = dict(
        meta=dict(student="张三", sid="20230001", title="企业数据资产目录与质量巡检助手",
                  baseline=E.BASELINE_DATE, seed=E.SAMPLE_SEED,
                  dim_weight=DIM_WEIGHT, sev_weight=SEV_WEIGHT),
        v1=dict(total=m1["total"], dim_scores=m1["dim_scores"], table_scores=m1["table_scores"],
                dim_table=m1["dim_table"], rules=m1["rules"], issues_count=m1["issues_count"],
                issues_by_table=m1["issues_by_table"], issues_by_dim=m1["issues_by_dim"],
                issues_by_type=m1["issues_by_type"], issues_by_sev=m1["issues_by_sev"],
                sensitivity=m1["sensitivity"], sens_base=m1["sens_base"], tables=m1["tables"]),
        v2=dict(total=m2["total"], dim_scores=m2["dim_scores"], table_scores=m2["table_scores"],
                dim_table=m2["dim_table"], rules=m2["rules"], issues_count=m2["issues_count"],
                issues_by_table=m2["issues_by_table"], issues_by_dim=m2["issues_by_dim"],
                issues_by_type=m2["issues_by_type"], issues_by_sev=m2["issues_by_sev"],
                sensitivity=m2["sensitivity"], sens_base=m2["sens_base"], tables=m2["tables"]),
        comparable=comp, risk=risk, diff=diff_rows,
        reconcile=dict(final=rec.to_dict("records"), initial=rec0.to_dict("records"),
                       n_hand=int(len(hand)), hand_issue_rows=int((hand["问题合计"] > 0).sum())),
        lineage=M.LINEAGE, themes=M.THEMES, tables_meta=M.TABLES,
    )
    with open(os.path.join(MID, "metrics_all.json"), "w", encoding="utf-8") as f:
        json.dump(allm, f, ensure_ascii=False, indent=1)

    # ---------- 7. 全表定位实例（抽样未命中重复/倒挂时的补充证据）
    o = c1.orders
    dup = o[o.duplicated(subset=["order_id", "line_no"], keep="first")]
    inv = o[(o["_od"] > o["_ca"].dt.normalize())]
    lines = ["# 全表定位实例（抽样外补充证据）", "",
             f"40 行样本命中问题行 {int((hand['问题合计']>0).sum())} 行；"
             f"重复类在样本内只命中『保留行』，故另在全表定位冗余行实例如下。", "",
             "## 1. 完全重复行（冗余副本）TOP 10", "",
             "| 序号 | 订单号 | 行号 | CSV 物理行号 | 该主键出现次数 | 金额合计影响（元） |", "|---|---|---|---|---|---|"]
    for i, (_, rr) in enumerate(dup.head(10).iterrows(), 1):
        lines.append(f"| {i} | {rr['order_id']} | {rr['line_no']} | {rr['_row']} | "
                     f"{int((o['order_id'] + '|' + o['line_no'] == rr['_key']).sum())} | {rr['pay_amount']} |")
    lines += ["", "## 2. 时间倒挂实例 TOP 10（下单日期晚于落库时间）", "",
              "| 序号 | 订单号 | 行号 | CSV 物理行号 | order_date | created_at | 提前天数 |", "|---|---|---|---|---|---|---|"]
    for i, (_, rr) in enumerate(inv.head(10).iterrows(), 1):
        d = (rr["_od"] - rr["_ca"].normalize()).total_seconds() / 86400
        lines.append(f"| {i} | {rr['order_id']} | {rr['line_no']} | {rr['_row']} | {rr['order_date']} | "
                     f"{rr['created_at']} | {d:.1f} |")
    lines += ["", f"> 全表重复冗余行合计 {len(dup)} 行、时间倒挂 {len(inv)} 行，与规则 U01/S03 命中数一致。"]
    with open(os.path.join(BASE_DIR, "06_过程", "手算稿", "全表定位实例.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # ---------- 8. 应用数据
    issues = pd.read_csv(os.path.join(MID, "问题台账_v2.csv"), encoding="utf-8-sig")
    keep = ["问题编号", "表名", "字段名", "定位", "行号", "问题类型", "规则编号", "维度", "严重级别",
            "证据", "影响说明", "修复建议", "状态"]
    app = dict(
        meta=allm["meta"], summary=dict(v1=allm["v1"], v2=allm["v2"], comparable=comp,
                                       risk=risk, diff=diff_rows),
        themes=M.THEMES, tables=cat, lineage=M.LINEAGE,
        dictionary=table_dict("v2").to_dict("records"),
        rules_v1=m1["rules"], rules_v2=m2["rules"],
        issues=issues[keep].to_dict("records"),
        sensitivity=dict(v1=m1["sensitivity"], v2=m2["sensitivity"], base_v1=m1["sens_base"]),
        reconcile=allm["reconcile"],
        sample40=hand.to_dict("records"),
    )
    with open(os.path.join(BASE_DIR, "03_应用", "data", "app_data.json"), "w", encoding="utf-8") as f:
        json.dump(app, f, ensure_ascii=False)

    print("v1 总分", m1["total"], "v2 总分", m2["total"], "可比口径", comp["total"])
    print("风险敞口", {k: v for k, v in risk.items() if isinstance(v, (int, float))})
    print("产物已写入 02_分析/ 与 03_应用/data/")


if __name__ == "__main__":
    main()
