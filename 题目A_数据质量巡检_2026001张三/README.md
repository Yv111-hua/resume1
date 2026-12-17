# 题目A｜企业数据资产目录与质量巡检助手

- 学号：2026001（占位）  姓名：张三（占位）  班级：23级大数据（数据管理方向）班
- 基准日：2026-12-01  随机种子：20261015

## 在线登录链接
https://data-quality-inspector-21886.app.workbuddy.host/?sharecode=INVLZO2OYF
演示账号 admin / 密码 123456（本地校验，离线可运行）

## 环境
Python 3.10+，依赖 pandas numpy matplotlib reportlab pillow。
安装：pip install pandas numpy matplotlib reportlab pillow

## 一键运行
```bash
cd 02_分析/计算脚本
python inspection_engine.py      # 核心巡检：读取原始数据→输出全部中间结果
python make_charts.py            # 生成4张图表
python make_report.py            # 生成分析报告PDF
python make_summary.py           # 生成一页纸摘要PDF
python make_video.py             # 生成演示画面
python make_narration.py         # 生成中文配音并混入视频
cd ../../03_应用 && python build_app.py   # 重建单文件Web应用
```

Web应用：双击 03_应用/data_quality_app.html 离线打开，或访问上方在线链接登录。

## 关键结果
- 数据规模：products 400 / customers 2,500 / orders 25,997 行
- v1 质量规则 15 条（覆盖六维度），v2 新增 5 条；总体质量分 95.06/100
- 人工40行基准与机器巡检对账：6类全部一致，检出率100%，漏报/误报均为0
- 数据字典 36 个字段（31核心+5扩展），每个字段含9项属性与判断依据
- 变更响应：退款孤儿15行、退款超额10行、渠道映射后非规范命中1073→0（口径统一非质量改善）

## 交付物索引
| 目录 | 内容 |
|---|---|
| 01_数据 | 原始数据(6个CSV,只读)、清洗后数据、原始数据说明 |
| 02_分析 | 计算脚本、中间结果(含summary.json)、图表脚本 |
| 03_应用 | 单文件Web应用、build_app.py、启动说明 |
| 04_报告 | 分析报告PDF、一页纸摘要PDF、4张图表 |
| 05_演示 | 演示视频MP4(3分03秒,含中文配音) |
| 06_过程 | 手算稿、对账表、决策日志、澄清单、AI使用与纠错记录、变更响应 |

## 复现与合规
所有数字来自 inspection_engine.py 一键重跑；原始文件不修改，清洗结果另存；
数据为模拟脱敏数据，仅用于教学。占位学号姓名请在提交前替换为真实信息。
