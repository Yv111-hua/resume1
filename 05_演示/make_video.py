# -*- coding: utf-8 -*-
"""make_video.py ｜ 把工具页面截图合成为带字幕的演示视频（无声版）｜张三 20230001"""
import os
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(BASE, "06_过程", "截图")
OUT = os.path.join(BASE, "05_演示")
W, H = 1920, 1080
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def pick_font(size):
    for idx in (2, 3, 1, 0):
        try:
            f = ImageFont.truetype(FONT_PATH, size, index=idx)
            if f.getbbox("数据质量巡检")[2] > 100:
                return f
        except Exception:
            continue
    return ImageFont.load_default()


F_TITLE = pick_font(64)
F_SUB = pick_font(30)
F_CAP = pick_font(34)
F_SMALL = pick_font(24)

# (图片, 时长秒, 标题, 字幕)
SEGS = [
    (None, 6, "企业数据资产目录与质量巡检助手", "题目A ｜ 23级大数据（数据管理方向）班 ｜ 张三 20230001"),
    ("01_登录页.png", 14, "一、登录：单账号演示登录", "打开 python app.py 自动进入登录页；账号 20230001，密码 dq2026。工具全离线运行，不连外网。"),
    ("02_巡检总览.png", 34, "二、巡检总览：总分 + 风险敞口", "v2 全量 93.34 分，v1 96.82 分，可比口径 96.94 分。左侧维度和条形，右侧四张表的记录数与问题数。关键看 KPI：金额勾稽差异 13.9 万元、退款双向不勾稽 172 笔。"),
    ("03_资产目录.png", 26, "三、资产目录：主题域 → 表 → 字段", "三个主题域、四张表。每张表给出粒度、行数、主键，粒度结论都来自数据验证，不是看字段名猜的。"),
    ("04_订单表详情.png", 26, "四、表详情：字段含义与判断依据", "订单表 14 个字段逐条给出业务含义、取值范围、责任人与判断依据；下端是关联关系与本表问题构成。"),
    ("05_质量规则.png", 26, "五、质量规则：35 条，可按维度筛选", "每条规则有判定条件、检查行数、命中行数、规则分与修复建议。规则之间不重复计数，勾稽规则只在有效范围内判定。"),
    ("06_问题台账.png", 34, "六、问题台账：11,272 条，行号可回溯", "按表、维度、级别、关键字筛选。每条带定位主键与 CSV 行号，例如这一行金额勾稽差 2,209.80 元，可回到原始文件第 8525 行核对。"),
    ("08_血缘关系.png", 22, "七、血缘：退款表用两字段联合关联", "退款表必须用 order_id + line_no 才能唯一回指订单行；单用 order_id 在一单多行时会一对多误配。门店主数据未提供，标为待确认。"),
    ("09_v1v2差异.png", 32, "八、变更响应：v1 与 v2 差异", "变更单三项全部落地：新增退款表、客户表两字段、渠道枚举改名。渠道规则命中从 1,587 降到 0，是口径统一而不是问题消失。"),
    ("10_人工对账.png", 32, "九、人工对账：240 格逐格核对", "40 行抽样 × 六类问题。初版检出率 84.62%、误报 1 条；三处差异逐条解释后，复核版 100%、零误报。"),
    (None, 8, "报告与过程材料", "治理报告 12 页 + 附录 2 页 ｜ 数据字典 39 字段 ｜ 35 条规则 ｜ 8 条决策 ｜ 3 例 AI 纠错"),
]


def title_card(title, sub):
    img = Image.new("RGB", (W, H), (18, 33, 47))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 8], fill=(79, 163, 165))
    tw = d.textlength(title, font=F_TITLE)
    d.text(((W - tw) / 2, H / 2 - 90), title, font=F_TITLE, fill=(255, 255, 255))
    sw = d.textlength(sub, font=F_SUB)
    d.text(((W - sw) / 2, H / 2 + 10), sub, font=F_SUB, fill=(160, 190, 210))
    d.text((W / 2 - 120, H / 2 + 90), "——— 数据治理专项 ———", font=F_SMALL, fill=(90, 120, 145))
    return img


def frame(path, title, caption):
    base = Image.new("RGB", (W, H), (245, 247, 250))
    shot = Image.open(path).convert("RGB")
    # 顶部标题条
    d0 = ImageDraw.Draw(base)
    d0.rectangle([0, 0, W, 74], fill=(18, 33, 47))
    d0.text((48, 20), title, font=F_SUB, fill=(255, 255, 255))
    # 截图等比缩放放进内容区
    area_h = H - 74 - 150
    scale = min((W - 80) / shot.width, area_h / shot.height)
    shot = shot.resize((int(shot.width * scale), int(shot.height * scale)), Image.LANCZOS)
    base.paste(shot, ((W - shot.width) // 2, 74 + (area_h - shot.height) // 2))
    # 底部字幕条
    d = ImageDraw.Draw(base)
    d.rectangle([0, H - 150, W, H], fill=(18, 33, 47))
    # 手动折行
    max_w = W - 120
    lines, cur = [], ""
    for ch in caption:
        if d.textlength(cur + ch, font=F_CAP) > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    lines.append(cur)
    y = H - 150 + 34
    for ln in lines[:2]:
        d.text((60, y), ln, font=F_CAP, fill=(235, 242, 248))
        y += 46
    return base


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    seg_files = []
    for i, (img, dur, title, cap) in enumerate(SEGS, 1):
        if img is None:
            pic = title_card(title, cap)
        else:
            p = os.path.join(SHOT, img)
            if not os.path.exists(p):
                print("缺图，跳过：", p)
                continue
            pic = frame(p, title, cap)
        png = os.path.join(tmp, f"f{i:02d}.png")
        pic.save(png)
        seg = os.path.join(tmp, f"s{i:02d}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-t", str(dur), "-r", "25",
                        "-vf", f"fade=t=in:st=0:d=0.5,fade=t=out:st={dur - 0.5}:d=0.5,format=yuv420p",
                        "-c:v", "libopenh264", "-b:v", "2500k", seg],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        seg_files.append(seg)
        print("段", i, dur, "s", title)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for s in seg_files:
            f.write(f"file '{s}'\n")
    out = os.path.join(OUT, "20230001-张三-企业数据资产目录与质量巡检助手.mp4")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dur = sum(s[1] for s in SEGS)
    print("视频完成：", out, "总时长约", dur // 60, "分", dur % 60, "秒")


if __name__ == "__main__":
    main()
