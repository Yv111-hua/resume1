# -*- coding: utf-8 -*-
"""
app.py ｜ 数据资产目录与质量巡检助手（离线 Web 工具，带登录）
作者：张三（学号 20230001）

启动：python app.py            （默认 127.0.0.1:8000，自动打开浏览器）
      PORT=8000 python app.py  （云平台部署时读 PORT，监听 0.0.0.0）
演示账号：20230001 / dq2026    （学号 / 密码，可在 config 中改）

数据来自 data/app_data.json（由 02_分析/计算脚本/run_pipeline.py 生成），
应用本身不做计算，只做检索与展示，保证"页面上看到的每个数字都能在中间结果里找到"。
"""
import json
import os
import threading
import webbrowser
from urllib.parse import urlencode

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE, "data", "app_data.json")
USER = {"username": "20230001", "password": "dq2026", "name": "张三（20230001）"}

app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET", "yunqi-dq-2026-zhangsan")

with open(DATA_PATH, encoding="utf-8") as f:
    D = json.load(f)

V1, V2 = D["summary"]["v1"], D["summary"]["v2"]
COMP, RISK, DIFF = D["summary"]["comparable"], D["summary"]["risk"], D["summary"]["diff"]
DIMS = ["完整性", "一致性", "有效性", "唯一性", "参照完整性", "及时性"]
TAB_CN = {"orders": "订单明细", "customers": "客户主数据", "products": "商品主数据", "refunds": "退款流水"}
SEV_ORDER = {"高": 0, "中": 1, "低": 2}


@app.context_processor
def inject_globals():
    return dict(user=session.get("user"), D=D, V1=V1, V2=V2, COMP=COMP, RISK=RISK,
                DIFF=DIFF, DIMS=DIMS, TAB_CN=TAB_CN)


def login_required(fn):
    from functools import wraps

    @wraps(fn)
    def inner(*a, **kw):
        if not session.get("user"):
            return redirect(url_for("login", next=request.path))
        return fn(*a, **kw)
    return inner


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("dashboard") if session.get("user") else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    err = None
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "").strip()
        if u == USER["username"] and p == USER["password"]:
            session["user"] = USER["name"]
            return redirect(request.args.get("next") or url_for("dashboard"))
        err = "账号或密码不正确（演示账号：20230001 / dq2026）"
    return render_template("login.html", err=err)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    dims = [(d, V1["dim_scores"].get(d), V2["dim_scores"].get(d)) for d in DIMS]
    tables = []
    for t in ["orders", "customers", "products", "refunds"]:
        meta = next((x for x in D["tables"] if x["name"] == t), {})
        tables.append(dict(name=t, cn=TAB_CN[t], rows=meta.get("rows"), cols=meta.get("cols"),
                           score=V2["table_scores"].get(t),
                           issues=V2["issues_by_table"].get(t, 0),
                           grain=meta.get("grain", ""), pk=meta.get("pk", "")))
    top = sorted(D["issues"], key=lambda x: (SEV_ORDER.get(x["严重级别"], 3), -int(x["行号"])))[:8]
    return render_template("dashboard.html", dims=dims, tables=tables, top=top,
                           risk=RISK, comp=COMP, diff=DIFF)


@app.route("/catalog")
@login_required
def catalog():
    q = request.args.get("q", "").strip()
    groups = []
    for th in D["themes"]:
        tabs = [t for t in D["tables"] if t["theme"] == th["key"]]
        if q:
            tabs = [t for t in tabs if q in t["cn"] or q in t["name"] or any(
                q in f["字段名"] or q in f["业务含义"] for f in t["fields"])]
        if tabs:
            groups.append(dict(theme=th, tables=tabs))
    return render_template("catalog.html", groups=groups, q=q)


@app.route("/table/<name>")
@login_required
def table_detail(name):
    t = next((x for x in D["tables"] if x["name"] == name), None)
    if not t:
        return redirect(url_for("catalog"))
    issues = [i for i in D["issues"] if i["表名"] == name]
    by_type = {}
    for i in issues:
        by_type[i["问题类型"]] = by_type.get(i["问题类型"], 0) + 1
    links = [l for l in D["lineage"] if name in (l["src"], l["dst"])]
    return render_template("table.html", t=t, by_type=sorted(by_type.items(), key=lambda x: -x[1]),
                           links=links, n_issues=len(issues), tab_cn=TAB_CN.get(name, name))


@app.route("/search")
@login_required
def search():
    q = request.args.get("q", "").strip()
    hits = []
    if q:
        for f in D["dictionary"]:
            if q in f["字段名"] or q in f["业务含义"] or q in f["取值范围或约束"]:
                hits.append(f)
        for i in D["issues"]:
            if q in i["定位"] or q in i["证据"]:
                hits.append(dict(表名=i["表名"], 字段名=i["字段名"], 业务含义=i["问题类型"],
                                 取值范围或约束=i["证据"], 行号=i["行号"], 规则编号=i["规则编号"]))
                if len(hits) > 300:
                    break
    return render_template("search.html", q=q, hits=hits[:200])


@app.route("/rules")
@login_required
def rules():
    ver = request.args.get("v", "v2")
    dim = request.args.get("dim", "")
    rs = D["rules_v2"] if ver == "v2" else D["rules_v1"]
    if dim:
        rs = [r for r in rs if r["dim"] == dim]
    rs = sorted(rs, key=lambda r: (DIMS.index(r["dim"]), -r["hits"]))
    return render_template("rules.html", rules=rs, ver=ver, dim=dim)


@app.route("/issues")
@login_required
def issues():
    f_tab = request.args.get("tab", "")
    f_dim = request.args.get("dim", "")
    f_sev = request.args.get("sev", "")
    f_q = request.args.get("q", "").strip()
    page = int(request.args.get("page", 1))
    per = 50
    rows = D["issues"]
    if f_tab:
        rows = [r for r in rows if r["表名"] == f_tab]
    if f_dim:
        rows = [r for r in rows if r["维度"] == f_dim]
    if f_sev:
        rows = [r for r in rows if r["严重级别"] == f_sev]
    if f_q:
        rows = [r for r in rows if f_q in r["定位"] or f_q in r["证据"] or f_q in r["字段名"]]
    total = len(rows)
    pages = max(1, (total + per - 1) // per)
    page = min(page, pages)
    chunk = rows[(page - 1) * per: page * per]
    qs = urlencode({k: v for k, v in dict(tab=f_tab, dim=f_dim, sev=f_sev, q=f_q).items() if v})
    return render_template("issues.html", rows=chunk, total=total, page=page, pages=pages, qs=qs,
                           f_tab=f_tab, f_dim=f_dim, f_sev=f_sev, f_q=f_q,
                           by_type=V2["issues_by_type"], by_sev=V2["issues_by_sev"])


@app.route("/dictionary")
@login_required
def dictionary():
    q = request.args.get("q", "").strip()
    rows = D["dictionary"]
    if q:
        rows = [r for r in rows if q in r["字段名"] or q in r["业务含义"] or q in r["表名"]]
    return render_template("dictionary.html", rows=rows, q=q)


@app.route("/lineage")
@login_required
def lineage():
    return render_template("lineage.html", links=D["lineage"])


@app.route("/diff")
@login_required
def diff():
    r1 = {r["rule_id"]: r for r in D["rules_v1"]}
    r2 = {r["rule_id"]: r for r in D["rules_v2"]}
    new_rules = [r2[k] for k in r2 if k not in r1]
    changed = [(r1[k], r2[k]) for k in r1 if k in r2 and r1[k]["hits"] != r2[k]["hits"]]
    return render_template("diff.html", new_rules=new_rules, changed=changed,
                           diff=DIFF, comp=COMP, risk=RISK)


@app.route("/reconcile")
@login_required
def reconcile():
    return render_template("reconcile.html", rec=D["reconcile"], sample=D["sample40"])


@app.route("/api/summary")
def api_summary():
    return jsonify(dict(v1=V1["total"], v2=V2["total"], comparable=COMP["total"],
                        table_scores=V2["table_scores"], dim_scores=V2["dim_scores"],
                        issues=V2["issues_count"]))


def open_browser():
    webbrowser.open("http://127.0.0.1:8000")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    print(f"数据资产目录与质量巡检助手已启动：http://{'127.0.0.1' if host == '127.0.0.1' else host}:{port}")
    print("演示账号 20230001 / 密码 dq2026")
    if host == "127.0.0.1":
        threading.Timer(1.2, open_browser).start()
    app.run(host=host, port=port, debug=False)
