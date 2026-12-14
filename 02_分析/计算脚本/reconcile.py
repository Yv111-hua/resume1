# -*- coding: utf-8 -*-
"""
reconcile.py ｜ 人工台账 × 机器巡检 逐条对账（含初版/复核版两套口径）
作者：张三（学号 20230001）

对账单元：40 行抽样 × 六类问题 = 240 格。
  命中(TP)/漏报(FN)/误报(FP)/一致(均为无 TN)
  检出率 = TP/(TP+FN)，误报 = FP
两套口径：
  初版 = 手算第一遍的结果（重复按『同主键出现多次』，渠道先去空格再比对）
  复核 = 对账后按 06_过程/对账表/差异解释.md 逐条修订的口径（重复只算冗余行，渠道按原始字节）
输出：06_过程/对账表/对账表_40行.csv、对账汇总.csv、对账汇总_初版.csv
"""
import csv
import os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MID = os.path.join(BASE, "02_分析", "中间结果")
OUT = os.path.join(BASE, "06_过程", "对账表")

CATS = ["空值", "重复", "孤儿外键", "格式不一致", "金额异常", "时间倒挂"]
RULE2CAT = {
    "C01": "空值", "C02": "空值", "C05": "空值",
    "U01": "重复",
    "F01": "孤儿外键", "F02": "孤儿外键", "F03": "孤儿外键", "F04": "孤儿外键",
    "S04": "格式不一致", "V05": "格式不一致", "S05": "格式不一致", "V06": "格式不一致",
    "V01": "金额异常", "V02": "金额异常", "V03": "金额异常", "V04": "金额异常",
    "S01": "金额异常", "S02": "金额异常", "V12": "金额异常", "S08": "金额异常",
    "S03": "时间倒挂", "T01": "时间倒挂",
}


def build(hand, issues):
    """返回 (对账明细, 复核汇总, 初版汇总)。"""
    rows = {int(h["源文件行号"]): h for h in hand}
    mach, detail = defaultdict(set), defaultdict(list)
    for it in issues:
        if it["表名"] != "orders":
            continue
        rn = int(it["行号"])
        if rn not in rows:
            continue
        cat = RULE2CAT.get(it["规则编号"])
        if cat:
            mach[rn].add(cat)
            detail[(rn, cat)].append(it["规则编号"])

    def flags(h, ver):
        d = {c: int(h[f"{c}标记"]) for c in CATS}
        if ver == "初版":
            d["重复"] = int(h["重复标记_初版"])
            d["格式不一致"] = int(h["格式标记_初版"])
        return d

    out, stat = [], {"初版": {c: dict(tp=0, fn=0, fp=0, tn=0) for c in CATS},
                     "复核": {c: dict(tp=0, fn=0, fp=0, tn=0) for c in CATS}}
    for h in hand:
        rn = int(h["源文件行号"])
        f0, f1 = flags(h, "初版"), flags(h, "复核")
        for c in CATS:
            b = 1 if c in mach.get(rn, set()) else 0
            rec = {"源文件行号": rn, "order_id": h["order_id"], "line_no": h["line_no"], "问题类别": c,
                   "机器判定": b, "机器规则": "、".join(sorted(set(detail.get((rn, c), [])))) or "—"}
            for ver, f in (("初版", f0), ("复核", f1)):
                a = f[c]
                k = ("tp" if (a and b) else "fn" if a else "fp" if b else "tn")
                stat[ver][c][k] += 1
                rec[f"人工_{ver}"] = a
                rec[f"结果_{ver}"] = {"tp": "命中", "fn": "漏报", "fp": "误报", "tn": "一致（均无）"}[k]
            rec["人工说明"] = h["问题说明"]
            out.append(rec)

    def summarize(ver):
        rows_, tot = [], dict(tp=0, fn=0, fp=0, tn=0)
        for c in CATS:
            s = stat[ver][c]
            for k in tot:
                tot[k] += s[k]
            rows_.append({"问题类别": c, "人工标记数": s["tp"] + s["fn"], "机器命中数": s["tp"] + s["fp"],
                          "命中": s["tp"], "漏报": s["fn"], "误报": s["fp"],
                          "检出率%": round(100 * s["tp"] / (s["tp"] + s["fn"]), 2) if (s["tp"] + s["fn"]) else 100.0,
                          "一致格数": s["tp"] + s["tn"], "一致率%": round(100 * (s["tp"] + s["tn"]) / 40, 2)})
        rows_.append({"问题类别": "合计", "人工标记数": tot["tp"] + tot["fn"], "机器命中数": tot["tp"] + tot["fp"],
                      "命中": tot["tp"], "漏报": tot["fn"], "误报": tot["fp"],
                      "检出率%": round(100 * tot["tp"] / (tot["tp"] + tot["fn"]), 2),
                      "一致格数": tot["tp"] + tot["tn"], "一致率%": round(100 * (tot["tp"] + tot["tn"]) / 240, 2)})
        return rows_
    return out, summarize("复核"), summarize("初版")


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(BASE, "06_过程", "手算稿", "人工问题台账_40行.csv"), encoding="utf-8-sig") as f:
        hand = list(csv.DictReader(f))
    with open(os.path.join(MID, "问题台账_v1.csv"), encoding="utf-8-sig") as f:
        issues = list(csv.DictReader(f))

    out, sum1, sum0 = build(hand, issues)

    def dump(path, rows):
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    dump(os.path.join(OUT, "对账表_40行.csv"), out)
    dump(os.path.join(OUT, "对账汇总.csv"), sum1)
    dump(os.path.join(OUT, "对账汇总_初版.csv"), sum0)

    for name, s in (("初版", sum0), ("复核", sum1)):
        t = s[-1]
        print(f"[{name}] 人工 {t['人工标记数']} 机器 {t['机器命中数']} 命中 {t['命中']} "
              f"漏报 {t['漏报']} 误报 {t['误报']} 检出率 {t['检出率%']}% 一致率 {t['一致率%']}%")
    print("\n复核版差异：")
    for r in out:
        if r["结果_复核"] in ("漏报", "误报"):
            print("  ", r)
    print("\n初版差异：")
    for r in out:
        if r["结果_初版"] in ("漏报", "误报"):
            print("  ", r["源文件行号"], r["order_id"], r["line_no"], r["问题类别"], r["结果_初版"],
                  "机器:", r["机器规则"])


if __name__ == "__main__":
    main()
