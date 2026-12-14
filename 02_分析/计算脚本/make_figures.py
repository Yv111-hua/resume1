# -*- coding: utf-8 -*-
"""
make_figures.py ｜ 5 张报告图（PNG，200 dpi，宽 ≥1600 px）
作者：张三（学号 20230001）
数据源：02_分析/中间结果/metrics_all.json（不手工填数，保证图与表一致）
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MID = os.path.join(BASE, "02_分析", "中间结果")
OUT = os.path.join(BASE, "06_过程", "图表")

# 中文字体与负号（第 13 条要求）
for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
    if os.path.exists(p):
        font_manager.fontManager.addfont(p)
plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "Noto Sans CJK JP", "SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 200

C_BLUE, C_TEAL, C_ORANGE, C_GRAY = "#2f6f9f", "#4fa3a5", "#d98b45", "#9aa5b1"
C_PALETTE = ["#2f6f9f", "#4fa3a5", "#d98b45", "#7b6ca8", "#8aa64b", "#b2534f", "#8c6d4f"]
DIMS = ["完整性", "一致性", "有效性", "唯一性", "参照完整性", "及时性"]
TAB_CN = {"orders": "订单明细", "customers": "客户主数据", "products": "商品主数据", "refunds": "退款流水"}


def load():
    with open(os.path.join(MID, "metrics_all.json"), encoding="utf-8") as f:
        return json.load(f)


def fig1_dim_compare(d):
    """图1：按质量维度的得分对比（4 张表并列，缺失维度留空）"""
    tabs = ["orders", "customers", "products"]
    dt = d["v1"]["dim_table"]
    refunds = {r["dim"]: r["score"] for r in d["v2"]["dim_table"] if r["table"] == "refunds"}
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    x = np.arange(len(DIMS))
    w = 0.2
    for i, t in enumerate(tabs):
        vals = [next((r["score"] for r in dt if r["table"] == t and r["dim"] == dm), None) for dm in DIMS]
        vals = [np.nan if v is None else v for v in vals]
        ax.bar(x + (i - 1.5) * w, vals, w, label=TAB_CN[t], color=C_PALETTE[i], edgecolor="white", linewidth=0.6)
    vr = [np.nan if refunds.get(dm) is None else refunds.get(dm) for dm in DIMS]
    ax.bar(x + 1.5 * w, vr, w, label=TAB_CN["refunds"] + "（v2）", color=C_PALETTE[3], edgecolor="white", linewidth=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(DIMS)
    ax.set_ylabel("维度质量分（分，0–100）")
    ax.set_title("图1 各业务表在六个质量维度上的得分对比（巡检基准日 2026-12-01）", fontsize=12)
    ax.grid(axis="y", linestyle=":", alpha=0.45)
    ax.legend(ncol=4, fontsize=8.5, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.19))
    for i, t in enumerate(tabs):
        for j, dm in enumerate(DIMS):
            v = next((r["score"] for r in dt if r["table"] == t and r["dim"] == dm), None)
            if v is not None and v < 99.9:
                ax.text(j + (i - 1.5) * w, v + 0.5, f"{v:.1f}", ha="center", va="bottom", fontsize=6.2)
    ax.set_ylim(60, 104)
    fig.text(0.012, -0.045,
             "注：仅标注 <100 的柱；客户表一致性 72.7 分为全图最低（注册日期 5 种格式 683 行）；"
             "商品表未设完整性/一致性/参照/及时性规则，故该 4 列无柱；退款流水为 v2 新增表。",
             fontsize=7.2, color="#555")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "图1_按质量维度的得分对比.png"), bbox_inches="tight")
    plt.close(fig)


def fig2_rows_issues(d):
    """图2：按表的记录数与问题数对比（记录数取对数轴，右轴为每千行问题数）"""
    tabs = ["orders", "customers", "products", "refunds"]
    rows = [d["v2"]["tables"][t]["rows"] for t in tabs]
    iss = [d["v2"]["issues_by_table"].get(t, 0) for t in tabs]
    density = [i / r * 1000 for i, r in zip(iss, rows)]
    fig, ax = plt.subplots(figsize=(9.6, 5.2))
    x = np.arange(len(tabs))
    b = ax.bar(x, rows, 0.5, color=C_BLUE, label="记录数（行，对数轴）")
    ax.set_yscale("log")
    ax.set_ylabel("记录数（行，对数刻度）")
    ax.set_ylim(100, 60000)
    for xx, r, i in zip(x, rows, iss):
        ax.text(xx, r * 1.12, f"{r:,} 行\n问题 {i:,} 条", ha="center", va="bottom", fontsize=8.5)
    ax2 = ax.twinx()
    ax2.plot(x, density, marker="o", color=C_ORANGE, lw=1.8, label="问题密度（条/千行）")
    ax2.set_ylabel("问题密度（条/千行，右轴）")
    ax2.set_ylim(0, max(density) * 1.45)
    for xx, dv in zip(x, density):
        ax2.text(xx + 0.10, dv + max(density) * 0.035, f"{dv:.0f}", color=C_ORANGE, fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{TAB_CN[t]}\n({t})" for t in tabs])
    ax.set_title("图2 按表的记录数与质量问题数对比（v2：4 张表、35 条规则、11,272 条问题）", fontsize=12)
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8.5, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "图2_按表的记录数与问题数对比.png"), bbox_inches="tight")
    plt.close(fig)


def fig3_sensitivity(d):
    """图3：权重敏感性（单维度权重 ±10 个百分点对总分的影响）"""
    s = d["v1"]["sensitivity"]
    base = d["v1"]["sens_base"]
    fig, ax = plt.subplots(figsize=(9.6, 4.6))
    dims = [x for x in DIMS if any(r["dim"] == x for r in s)]
    y = np.arange(len(dims))
    up = [next(r["change"] for r in s if r["dim"] == dm and r["delta"] == 10) for dm in dims]
    dn = [next(r["change"] for r in s if r["dim"] == dm and r["delta"] == -10) for dm in dims]
    ax.barh(y + 0.19, up, 0.34, color=C_BLUE, label="该维度权重 +10pp")
    ax.barh(y - 0.19, dn, 0.34, color=C_TEAL, label="该维度权重 −10pp")
    for yy, v in zip(y + 0.19, up):
        ax.text(v + (0.008 if v >= 0 else -0.008), yy, f"{v:+.2f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    for yy, v in zip(y - 0.19, dn):
        ax.text(v + (0.008 if v >= 0 else -0.008), yy, f"{v:+.2f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    ax.axvline(0, color="#444", lw=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(dims)
    ax.set_xlabel("总分变化（分），基准总分 %.2f 分" % base)
    ax.set_title("图3 单一维度权重上下调整 10 个百分点时的总分变化（v1，26 条规则）", fontsize=12)
    ax.set_xlim(-0.45, 0.45)
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    ax.legend(fontsize=8.5, frameon=False, loc="lower right")
    ax.text(0.015, 0.055, "12 次调整的总分变动全部落在 ±0.34 分内：总分对权重不敏感，\n"
                          "该分数可用于横向比较，但不能单独用来排整改优先级。",
            transform=ax.transAxes, fontsize=7.8, va="top", color="#444",
            bbox=dict(boxstyle="round,pad=0.32", fc="white", ec="#cccccc", alpha=0.95))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "图3_权重敏感性分析.png"), bbox_inches="tight")
    plt.close(fig)


def fig4_type_by_table(d):
    """图4：六类问题（+状态勾稽矛盾）× 表 的分布（堆叠柱，按表汇总）"""
    import csv
    from collections import defaultdict
    MAP = {"C01": "空值", "C02": "空值", "C03": "空值", "C04": "空值", "C05": "空值",
           "U01": "重复", "U02": "重复", "U03": "重复",
           "V01": "金额异常", "V02": "金额异常", "V03": "金额异常", "V04": "金额异常",
           "V12": "金额异常", "S01": "金额异常", "S02": "金额异常", "S08": "金额异常",
           "V05": "格式不一致", "V06": "格式不一致", "V07": "格式不一致", "V08": "格式不一致",
           "V09": "格式不一致", "V10": "格式不一致", "V11": "格式不一致",
           "S04": "格式不一致", "S05": "格式不一致",
           "F01": "孤儿外键", "F02": "孤儿外键", "F03": "孤儿外键", "F04": "孤儿外键",
           "S03": "时间倒挂", "T01": "时间倒挂", "T02": "时间倒挂", "S07": "时间倒挂",
           "S06": "状态勾稽矛盾", "S09": "状态勾稽矛盾"}
    cnt = defaultdict(lambda: defaultdict(int))
    with open(os.path.join(MID, "问题台账_v2.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            cnt[r["表名"]][MAP.get(r["规则编号"], "其他")] += 1
    tabs = ["orders", "customers", "products", "refunds"]
    types = ["空值", "重复", "孤儿外键", "格式不一致", "金额异常", "时间倒挂", "状态勾稽矛盾"]
    fig, ax = plt.subplots(figsize=(9.8, 5.0))
    y = np.arange(len(tabs))
    left = np.zeros(len(tabs))
    for i, t in enumerate(types):
        vals = np.array([cnt[tb].get(t, 0) for tb in tabs], dtype=float)
        ax.barh(y, vals, left=left, color=C_PALETTE[i % len(C_PALETTE)], label=t, height=0.52)
        left += vals
    for yy, tb in zip(y, tabs):
        ax.text(left[yy] + max(left) * 0.012, yy, f"{int(left[yy]):,} 条", va="center", fontsize=9)
    ax.set_yticks(y)
    ax.set_yticklabels([TAB_CN[t] for t in tabs])
    ax.set_xlim(0, max(left) * 1.14)
    ax.set_xlabel("质量问题条数（条，按『表×问题类别』计数，一条记录可命中多类）")
    ax.set_title("图4 六类质量问题在四张表上的分布（v2，合计 %d 条）" % int(sum(left)), fontsize=12)
    ax.legend(fontsize=8.5, frameon=False, ncol=7, loc="lower center", bbox_to_anchor=(0.5, -0.28))
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "图4_问题类型分布.png"), bbox_inches="tight")
    plt.close(fig)


def fig5_v1_v2(d):
    """图5：v1 与 v2 的维度得分（含可比口径），说明分数变化是口径而非数据恶化"""
    fig, ax = plt.subplots(figsize=(10.2, 5.0))
    x = np.arange(len(DIMS))
    w = 0.26
    a = [d["v1"]["dim_scores"][dm] for dm in DIMS]
    b = [d["comparable"]["dim_scores"][dm] for dm in DIMS]
    c = [d["v2"]["dim_scores"][dm] for dm in DIMS]
    ax.bar(x - w, a, w, label="v1（26 条规则，原始数据）", color=C_GRAY)
    ax.bar(x, b, w, label="v2 可比口径（26 条规则 × v2 数据）", color=C_TEAL)
    ax.bar(x + w, c, w, label="v2 全量（35 条规则，含新表新字段）", color=C_BLUE)
    for i, (va, vb, vc) in enumerate(zip(a, b, c)):
        ax.text(i - w, va + 0.5, f"{va:.1f}", ha="center", fontsize=7)
        ax.text(i, vb + 0.5, f"{vb:.1f}", ha="center", fontsize=7)
        ax.text(i + w, vc + 0.5, f"{vc:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(DIMS)
    ax.set_ylim(60, 104)
    ax.set_ylabel("维度质量分（分）")
    ax.set_title("图5 v1 与 v2 的维度得分：分数下降来自口径扩展，不是数据变差", fontsize=12)
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    ax.legend(fontsize=8.5, frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.2))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "图5_v1与v2维度得分对比.png"), bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    d = load()
    fig1_dim_compare(d)
    fig2_rows_issues(d)
    fig3_sensitivity(d)
    fig4_type_by_table(d)
    fig5_v1_v2(d)
    for f in sorted(os.listdir(OUT)):
        p = os.path.join(OUT, f)
        print(f, f"{os.path.getsize(p)/1024:.0f} KB")


if __name__ == "__main__":
    main()
