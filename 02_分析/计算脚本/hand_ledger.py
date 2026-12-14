# -*- coding: utf-8 -*-
"""
hand_ledger.py ｜ 40 行人工问题台账（手算稿）生成脚本
作者：张三（学号 20230001）

设计原则（对账可信的前提）：
1) 抽样命令按教师指定执行，只此一处使用 pandas：
   pd.read_csv('orders.csv', dtype=str).sample(n=40, random_state=20261015)
2) 逐行逐列的六类判断**不调用引擎 dq_engine.py 的任何函数**，全部用 csv + datetime
   从零实现，等价于在 Excel 中逐行看数、逐格套公式。金额勾稽把算式逐条打印出来，
   便于教师在 Excel 中复算。
3) 业务正常空值（线上订单 store_id 为空、多行订单的 line_no>1）不计入问题，
   与机器规则口径一致但判断过程独立。
输出：06_过程/手算稿/人工问题台账_40行.csv、抽样索引.csv、手算明细.md
"""
import csv
import hashlib
import os
from collections import defaultdict
from datetime import datetime

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(BASE, "01_数据", "原始数据")
OUT = os.path.join(BASE, "06_过程", "手算稿")
SEED = 20261015

STD_CH = {"线上", "线下", "小程序", "电商"}
STD_STORE = {"S01", "S02", "S03", "S04", "S05", "S06"}
BASELINE = datetime(2026, 12, 1)


def read_csv_plain(name):
    """纯标准库读取，返回 (表头, 行列表, 行号列表)。行号=数据行序号(1起)，CSV 物理行=序号+1。"""
    path = os.path.join(RAW, name)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = list(csv.reader(f))
    head = [h.strip() for h in rd[0]]
    rows, nos = [], []
    for i, r in enumerate(rd[1:], start=1):
        r = (r + [""] * len(head))[: len(head)]
        rows.append(dict(zip(head, r)))
        nos.append(i)
    return head, rows, nos


def pdate(s, fmts=("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%d/%m/%Y")):
    """日期解析：逐格式尝试，返回 (datetime|None, 命中的格式名)。顺序与引擎一致，便于对账。"""
    s = (s or "").strip()
    if not s:
        return None, "空值"
    for f in fmts:
        try:
            return datetime.strptime(s, f), f
        except ValueError:
            continue
    return None, "无法解析"


def num(s):
    s = (s or "").strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    os.makedirs(OUT, exist_ok=True)
    # ---------- 1. 抽样（教师指定命令，唯一使用 pandas 的地方）
    raw = pd.read_csv(os.path.join(RAW, "orders.csv"), dtype=str)
    sample = raw.sample(n=40, random_state=SEED)          # 指定随机种子，复现同一批 40 行
    idx = list(sample.index)

    _, orders, nos = read_csv_plain("orders.csv")
    _, cust_rows, _ = read_csv_plain("customers_v2.csv" if os.path.exists(
        os.path.join(RAW, "customers_v2.csv")) else "customers.csv")
    _, prod_rows, _ = read_csv_plain("products.csv")

    cust_ids = {r["customer_id"] for r in cust_rows}
    prod_ids = {r["product_id"] for r in prod_rows}
    cost_price = {r["product_id"]: num(r["cost_price"]) for r in prod_rows}

    # 主键重复计数：全表扫一遍，(order_id,line_no) 出现次数
    key_count = defaultdict(int)
    key_first = {}
    for i2, r in enumerate(orders, start=1):
        k2 = (r["order_id"], r["line_no"])
        key_count[k2] += 1
        key_first.setdefault(k2, i2 + 1)   # 该主键首次出现的 CSV 物理行号

    ledger, detail_md = [], []
    for seq, i in enumerate(idx, start=1):
        r = orders[i]
        flags = {k: 0 for k in ["空值", "重复", "孤儿外键", "格式不一致", "金额异常", "时间倒挂"]}
        notes, formula = [], []

        # ---- 空值（业务正常空值不计：线上/电商/小程序订单 store_id 为空）
        miss = []
        if (r["customer_id"] or "").strip() == "":
            miss.append("customer_id 空→客户不可归属")
        if (r["cost_amount"] or "").strip() == "":
            miss.append("cost_amount 空→成本需推算")
        if miss:
            flags["空值"] = 1
            notes += miss
        if (r["store_id"] or "").strip() == "" and r["channel"].strip() in {"线上", "电商", "小程序", "线上商城", "OFFLINE"}:
            notes.append("store_id 空属业务正常（线上单），不计问题")

        # ---- 重复
        k = (r["order_id"], r["line_no"])
        if key_count[k] > 1 and key_first[k] != i + 2:   # i 为 0 起索引，物理行号 = i+2
            flags["重复"] = 1
            notes.append(f"({k[0]},{k[1]}) 全表出现 {key_count[k]} 次，本行为冗余副本（首行在 CSV 第 {key_first[k]} 行）")
        if key_count[k] > 1:
            dup_v0 = 1   # 初版口径：同主键出现多次即标记（对账时发现多标，已改为冗余行口径）
        else:
            dup_v0 = 0

        # ---- 孤儿外键
        if (r["customer_id"] or "").strip() and r["customer_id"] not in cust_ids:
            flags["孤儿外键"] = 1
            notes.append(f"customer_id={r['customer_id']} 在客户表查无此人")
        if r["product_id"] not in prod_ids:
            flags["孤儿外键"] = 1
            notes.append(f"product_id={r['product_id']} 在商品表查无此品")
        if (r["store_id"] or "").strip() and r["store_id"] not in STD_STORE:
            flags["孤儿外键"] = 1
            notes.append(f"store_id={r['store_id']} 不在 S01–S06 门店主数据")

        # ---- 格式不一致（日期/渠道）
        od, odf = pdate(r["order_date"])
        if odf != "%Y-%m-%d":
            flags["格式不一致"] = 1
            notes.append(f"order_date=『{r['order_date']}』格式={odf}")
        if r["channel"] not in STD_CH:
            flags["格式不一致"] = 1
            notes.append(f"channel=『{r['channel']}』非标准四值（核对字节：{'含尾随空格' if r['channel']!=r['channel'].strip() else '英文/别名'}）")
        fmt_v0 = 1 if (odf != "%Y-%m-%d" or r["channel"].strip() not in STD_CH) else 0

        # ---- 金额异常（逐格算式，写进 hand 明细）
        q, up, dr, pay, cost = (num(r["quantity"]), num(r["unit_price"]),
                                num(r["discount_rate"]), num(r["pay_amount"]), num(r["cost_amount"]))
        if q is not None and q <= 0:
            flags["金额异常"] = 1
            notes.append(f"quantity={r['quantity']} 非正")
        if up is not None and up <= 0:
            flags["金额异常"] = 1
            notes.append(f"unit_price={r['unit_price']} 非正")
        if dr is not None and not (0 <= dr <= 1):
            flags["金额异常"] = 1
            notes.append(f"discount_rate={r['discount_rate']} 越界")
        if pay is not None and pay < 0:
            flags["金额异常"] = 1
            notes.append(f"pay_amount={r['pay_amount']} 为负")
        if None not in (q, up, dr, pay) and 0 <= dr <= 1 and q > 0 and up > 0:
            calc = round(up * q * (1 - dr), 2)
            gap = round(pay - calc, 2)
            formula.append(f"{up}×{q}×(1-{dr})={calc:.2f}，实付 {pay:.2f}，差 {gap:+.2f}")
            if abs(gap) > 0.02:
                flags["金额异常"] = 1
                notes.append(f"金额勾稽差 {gap:+.2f} 元（>0.02 元容差）")
        if cost is not None and q is not None and q > 0 and cost_price.get(r["product_id"]) is not None:
            ccalc = round(cost_price[r["product_id"]] * q, 2)
            if abs(cost - ccalc) > 0.5:
                flags["金额异常"] = 1
                notes.append(f"成本勾稽 {cost:.2f} vs 主表成本×数量 {ccalc:.2f}")

        # ---- 时间倒挂（下单日期晚于落库日期，或晚于基准日）
        ca, _ = pdate((r["created_at"] or "")[:10], ("%Y-%m-%d",))
        if od and ca and od.date() > ca.date():
            flags["时间倒挂"] = 1
            notes.append(f"下单 {r['order_date']} 晚于落库 {(r['created_at'] or '')[:10]}")
        if od and od > BASELINE:
            flags["时间倒挂"] = 1
            notes.append(f"下单日期晚于基准日 2026-12-01（未来日期）")

        ledger.append({
            "抽样序号": seq, "源文件行号": i + 2, "order_id": r["order_id"], "line_no": r["line_no"],
            "order_date": r["order_date"], "customer_id": r["customer_id"], "product_id": r["product_id"],
            "quantity": r["quantity"], "unit_price": r["unit_price"], "discount_rate": r["discount_rate"],
            "pay_amount": r["pay_amount"], "cost_amount": r["cost_amount"], "channel": r["channel"],
            "store_id": r["store_id"], "order_status": r["order_status"], "created_at": r["created_at"],
            **{f"{k}标记": v for k, v in flags.items()},
            "问题合计": sum(flags.values()), "问题说明": "；".join(notes) or "无",
            "重复标记_初版": dup_v0, "格式标记_初版": fmt_v0,
        })
        if len(detail_md) < 12:   # 前 12 行写逐格算式，作为手算稿的可读部分
            detail_md.append(
                f"| {seq} | {r['order_id']} 行{r['line_no']} | {r['order_date']} | "
                f"{r['quantity']} × {r['unit_price']} × (1-{r['discount_rate']}) | "
                f"{'；'.join(formula) if formula else '不适用（数量/单价/折扣异常，不做勾稽）'} | "
                f"{' / '.join(k for k, v in flags.items() if v) or '无'} |")

    # 写台账
    cols = list(ledger[0].keys())
    with open(os.path.join(OUT, "人工问题台账_40行.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(ledger)

    # 写抽样索引（含抽样命令与指纹，供复核）
    with open(os.path.join(OUT, "抽样索引.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["抽样序号", "DataFrame行索引", "CSV物理行号", "order_id", "line_no", "整行MD5"])
        for seq, (i, r) in enumerate(zip(idx, ledger), start=1):
            md5 = hashlib.md5(("|".join(orders[i].values())).encode()).hexdigest()[:12]
            w.writerow([seq, i, i + 2, r["order_id"], r["line_no"], md5])

    # 写手算明细说明
    with open(os.path.join(OUT, "手算明细.md"), "w", encoding="utf-8") as f:
        f.write("# 手算明细（40 行抽样逐格算式，节选前 12 行）\n\n")
        f.write("抽样命令（教师指定）：`pd.read_csv('orders.csv', dtype=str)"
                ".sample(n=40, random_state=20261015)`；"
                "本表『源文件行号』= DataFrame 索引 + 2（含表头）。\n\n")
        f.write("| 序号 | 订单行 | 下单日期 | 勾稽算式 | 实付 vs 应算 | 六类标记 |\n")
        f.write("|---|---|---|---|---|---|\n")
        f.write("\n".join(detail_md) + "\n")
        f.write("\n> 判定口径：空值只计『业务不应为空』的字段（线上单 store_id 为空属正常）；"
                "金额勾稽容差 0.02 元；成本勾稽容差 0.5 元；日期倒挂比较到『日』。\n")

    # 汇总
    stat = {k: sum(x[f"{k}标记"] for x in ledger) for k in ["空值", "重复", "孤儿外键", "格式不一致", "金额异常", "时间倒挂"]}
    print("40 行六类命中：", stat, "；有问题行数：", sum(1 for x in ledger if x["问题合计"] > 0))
    return ledger


if __name__ == "__main__":
    main()
