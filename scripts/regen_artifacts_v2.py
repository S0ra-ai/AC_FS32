"""
Regenerate AC_FS32 deliverable artifacts (v2 — clean, no titles/captions inside images, simulated data filled).

Output: C:\\Users\\13750\\Desktop\\AC_FS32_图表资料包\\
"""
from __future__ import annotations
import os, math, random, datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path(r"C:\Users\13750\Desktop\AC_FS32_图表资料包")
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "editable").mkdir(exist_ok=True)
(OUT / "sources").mkdir(exist_ok=True)

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BD  = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_HEI = r"C:\Windows\Fonts\simhei.ttf"

def F(size, bold=False):
    p = FONT_BD if bold else FONT_REG
    try: return ImageFont.truetype(p, size)
    except: return ImageFont.truetype(FONT_HEI, size)

# Palette
BG     = "#f4f6fb"
CARD   = "#ffffff"
BORDER = "#e3e7ef"
TEXT   = "#1d1d1f"
MUTED  = "#606a78"
BLUE   = "#007aff"
GREEN  = "#34c759"
ORANGE = "#ff9500"
RED    = "#ff3b30"
PURPLE = "#5856d6"
TEAL   = "#5ac8fa"

def new_canvas(w=1920, h=1080, bg=BG):
    img = Image.new("RGB", (w, h), bg)
    return img, ImageDraw.Draw(img)

def rounded(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def shadow_card(img, box, r=20, blur=12, alpha=40):
    x0,y0,x1,y1 = box
    sw = x1-x0+blur*2; sh = y1-y0+blur*2
    sh_img = Image.new("RGBA", (sw, sh), (0,0,0,0))
    sd = ImageDraw.Draw(sh_img)
    sd.rounded_rectangle((blur, blur, sw-blur, sh-blur), radius=r, fill=(15,23,42,alpha))
    sh_img = sh_img.filter(ImageFilter.GaussianBlur(blur/2))
    img.paste(sh_img, (x0-blur, y0-blur+4), sh_img)

def text_center(d, xy, txt, font, fill=TEXT):
    bbox = d.textbbox((0,0), txt, font=font)
    w = bbox[2]-bbox[0]; h = bbox[3]-bbox[1]
    d.text((xy[0]-w/2, xy[1]-h/2), txt, font=font, fill=fill)

def text_size(d, txt, font):
    b = d.textbbox((0,0), txt, font=font)
    return b[2]-b[0], b[3]-b[1]

def arrow(d, p1, p2, color=TEXT, width=3, head=12):
    d.line([p1, p2], fill=color, width=width)
    import math as M
    ang = M.atan2(p2[1]-p1[1], p2[0]-p1[0])
    a1 = ang + M.pi*5/6; a2 = ang - M.pi*5/6
    pts = [p2,
        (p2[0]+head*M.cos(a1), p2[1]+head*M.sin(a1)),
        (p2[0]+head*M.cos(a2), p2[1]+head*M.sin(a2))]
    d.polygon(pts, fill=color)

# ============================================================
# 1-1 系统架构数据流图 — 简洁横向流程
# ============================================================
def gen_1_1():
    img, d = new_canvas()
    nodes = [
        ("语音 / 文本输入", BLUE,   "用户端"),
        ("意图规划",       PURPLE, "云 / 边规划"),
        ("约束校验与修复", ORANGE, "云 / 边规划"),
        ("动作下发",       TEAL,   "云 / 边规划"),
        ("车端执行",       GREEN,  "车端"),
        ("观测回传",       BLUE,   "车端"),
    ]
    n = len(nodes)
    box_w, box_h = 230, 110
    gap = 70
    total_w = n * box_w + (n-1) * gap
    start_x = (1920 - total_w) // 2
    y = 380

    # 分层背景带（用户端 / 云·边 / 车端）
    band_y0 = y - 70
    band_y1 = y + box_h + 30
    # 用户端：节点 0
    bx0 = start_x - 30
    bx1 = start_x + box_w + 24
    rounded(d, (bx0, band_y0, bx1, band_y1), 18, fill="#eef5ff")
    # 云 / 边规划：节点 1-3
    bx0 = start_x + (box_w+gap)*1 - 24
    bx1 = start_x + (box_w+gap)*3 + box_w + 24
    rounded(d, (bx0, band_y0, bx1, band_y1), 18, fill="#f3f0ff")
    # 车端：节点 4-5
    bx0 = start_x + (box_w+gap)*4 - 24
    bx1 = start_x + (box_w+gap)*5 + box_w + 30
    rounded(d, (bx0, band_y0, bx1, band_y1), 18, fill="#ecfdf3")

    # 顶部分组标题
    grp_x_user = start_x + box_w/2
    grp_x_cloud = start_x + (box_w+gap)*2 + box_w/2
    grp_x_car = start_x + (box_w+gap)*4 + (box_w + gap + box_w)/2
    text_center(d, (grp_x_user,  y-95), "用户端",     F(26, True), BLUE)
    text_center(d, (grp_x_cloud, y-95), "云 / 边规划", F(26, True), PURPLE)
    text_center(d, (grp_x_car,   y-95), "车端",       F(26, True), GREEN)

    centers = []
    for i, (label, color, _grp) in enumerate(nodes):
        x = start_x + i * (box_w + gap)
        shadow_card(img, (x, y, x+box_w, y+box_h), r=22)
        rounded(d, (x, y, x+box_w, y+box_h), 22, fill=CARD, outline=color, width=3)
        text_center(d, (x+box_w/2, y+box_h/2), label, F(24, True), TEXT)
        centers.append((x+box_w/2, y+box_h/2))
        if i > 0:
            prev_x = start_x + (i-1) * (box_w + gap) + box_w
            arrow(d, (prev_x+8, y+box_h/2), (x-8, y+box_h/2), TEXT, 3, 14)

    # Watcher 闭环：从 观测回传 ↓ 到 Watcher 卡 → ↑ 回到 意图规划
    wcx = (centers[1][0] + centers[4][0]) / 2
    wcy = y + 270
    ww = 520; wh = 92
    wx0 = wcx - ww/2; wy0 = wcy
    wx1 = wcx + ww/2; wy1 = wcy + wh
    shadow_card(img, (int(wx0), int(wy0), int(wx1), int(wy1)), r=20, alpha=30)
    rounded(d, (int(wx0), int(wy0), int(wx1), int(wy1)), 20, fill="#fff7e6", outline=ORANGE, width=2)
    text_center(d, (wcx, wcy+30), "安全守护 / 自动重规划", F(26, True), ORANGE)
    text_center(d, (wcx, wcy+62), "异常时回退并触发新一轮规划", F(20), MUTED)

    # 下行：从 观测回传 中部底端 → 直下到 Watcher 顶端右侧
    obs_cx = centers[5][0]
    d.line([(obs_cx, y+box_h+8), (obs_cx, wcy-6)], fill=ORANGE, width=3)
    d.line([(obs_cx, wcy-6), (wx1-30, wcy-6)], fill=ORANGE, width=3)
    arrow(d, (wx1-30, wcy-12), (wx1-30, wcy-6+1), ORANGE, 3, 12)

    # 上行：从 Watcher 顶端左侧 → 直上到 意图规划 中部底端
    plan_cx = centers[1][0]
    d.line([(wx0+30, wcy-6), (plan_cx, wcy-6)], fill=ORANGE, width=3)
    d.line([(plan_cx, wcy-6), (plan_cx, y+box_h+8)], fill=ORANGE, width=3)
    arrow(d, (plan_cx, y+box_h+18), (plan_cx, y+box_h+8), ORANGE, 3, 12)

    # 链路图例（左下）
    lx, ly = 200, wcy + wh + 60
    d.line([(lx, ly), (lx+50, ly)], fill=TEXT, width=3); arrow(d, (lx+38, ly), (lx+50, ly), TEXT, 3, 10)
    d.text((lx+62, ly-12), "正向数据流", font=F(20), fill=TEXT)
    d.line([(lx+260, ly), (lx+310, ly)], fill=ORANGE, width=3); arrow(d, (lx+298, ly), (lx+310, ly), ORANGE, 3, 10)
    d.text((lx+322, ly-12), "守护 / 重规划反馈", font=F(20), fill=ORANGE)

    img.save(OUT / "1-1_系统总体架构数据流图.png")
    print("✓ 1-1")

# ============================================================
# 1-3 四阶段对比 — 2x2 卡片
# ============================================================
def gen_1_3():
    """四阶段：左 原始 / 中 校验·修复 / 右 修复后 / 底 执行回报。统一 Apple 浅色卡片风格。"""
    img, d = new_canvas()

    # 小工具：画 X / 勾 圆形徽章 (避免字体 tofu)
    def badge_x(cx, cy, r=11, color=RED):
        d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=color)
        d.line([(cx-r*0.45, cy-r*0.45), (cx+r*0.45, cy+r*0.45)], fill="#fff", width=2)
        d.line([(cx+r*0.45, cy-r*0.45), (cx-r*0.45, cy+r*0.45)], fill="#fff", width=2)
    def badge_ok(cx, cy, r=11, color=GREEN):
        d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=color)
        d.line([(cx-r*0.5, cy+r*0.05), (cx-r*0.1, cy+r*0.45), (cx+r*0.55, cy-r*0.4)],
               fill="#fff", width=2)

    # ---------- 顶部 stage indicator (统一 Apple 调色) ----------
    stages = [
        ("1", "原始输出",   BLUE),
        ("2", "校验拦截",   ORANGE),
        ("3", "自动修复",   PURPLE),
        ("4", "执行成功",   GREEN),
    ]
    ind_y = 90
    cx_list = [340 + i*420 for i in range(4)]
    for i in range(3):
        d.line([(cx_list[i]+38, ind_y), (cx_list[i+1]-38, ind_y)],
               fill="#cbd5e1", width=4)
    for cx, (num, name, color) in zip(cx_list, stages):
        d.ellipse((cx-38, ind_y-38, cx+38, ind_y+38), fill=color, outline="#fff", width=4)
        text_center(d, (cx, ind_y), num, F(28, True), "#fff")
        text_center(d, (cx, ind_y+58), name, F(22, True), TEXT)

    # ---------- 主区 ----------
    main_y0 = 200
    main_y1 = 850
    panel_w = 620
    mid_w   = 320
    sx0 = (1920 - (2*panel_w + mid_w + 60)) // 2
    left  = (sx0,                    main_y0, sx0+panel_w,                main_y1)
    mid   = (sx0+panel_w+30,         main_y0, sx0+panel_w+30+mid_w,        main_y1)
    right = (sx0+panel_w+60+mid_w,   main_y0, sx0+2*panel_w+60+mid_w,      main_y1)

    # === 左面板：原始 JSON (浅色风格) ===
    shadow_card(img, left, r=22)
    rounded(d, left, 22, fill=CARD, outline=BORDER, width=1)
    # title bar
    rounded(d, (left[0], left[1], left[2], left[1]+50), 22, fill="#eff6ff")
    d.rectangle((left[0], left[1]+30, left[2], left[1]+50), fill="#eff6ff")
    for k, c in enumerate([RED, ORANGE, GREEN]):
        d.ellipse((left[0]+18+k*22, left[1]+18, left[0]+32+k*22, left[1]+32), fill=c)
    d.text((left[0]+96, left[1]+14), "raw_plan.json   ·   LLM 直出", font=F(20, True), fill=BLUE)
    rounded(d, (left[2]-150, left[1]+14, left[2]-18, left[1]+42), 12, fill=RED)
    badge_x(left[2]-138, left[1]+28, r=8, color="#ffffff")
    # 用普通 ellipse 覆盖再画白底, 然后写文字
    d.ellipse((left[2]-146, left[1]+20, left[2]-130, left[1]+36), fill="#ffffff")
    d.line([(left[2]-143, left[1]+24), (left[2]-133, left[1]+33)], fill=RED, width=2)
    d.line([(left[2]-133, left[1]+24), (left[2]-143, left[1]+33)], fill=RED, width=2)
    text_center(d, (left[2]-78, left[1]+28), "拦截 4 项", F(16, True), "#fff")

    # 浅色代码块
    code_y = left[1] + 70
    code_box = (left[0]+16, code_y, left[2]-16, left[3]-110)
    rounded(d, code_box, 12, fill="#f8fafc", outline="#e2e8f0", width=1)
    raw_lines = [
        ("text",   "{",                             None),
        ("err",    '  "action":  "go",',            "未知动作"),
        ("err",    '  "speed":   5.0',              "越界 [0, 1.5]"),
        ("text",   "}",                             None),
        ("blank",  "",                              None),
        ("err",    '  缺少必填字段: task_id',         None),
        ("err",    '  缺少必填字段: target_pose',     None),
    ]
    ly = code_y + 22
    for kind, ln, note in raw_lines:
        if kind == "blank":
            ly += 18; continue
        color = "#b91c1c" if kind == "err" else "#334155"
        d.text((code_box[0]+24, ly), ln, font=F(20), fill=color)
        if note:
            d.text((code_box[2]-200, ly), note, font=F(16), fill="#c2410c")
        ly += 32
    # 字段统计条
    sb_y = left[3] - 70
    rounded(d, (left[0]+16, sb_y, left[2]-16, sb_y+44), 12, fill="#fef2f2")
    d.text((left[0]+30, sb_y+12), "字段完整度", font=F(18, True), fill="#991b1b")
    bar_x0 = left[0]+170; bar_x1 = left[2]-90
    rounded(d, (bar_x0, sb_y+18, bar_x1, sb_y+30), 6, fill="#fee2e2")
    rounded(d, (bar_x0, sb_y+18, bar_x0+int((bar_x1-bar_x0)*0.4), sb_y+30), 6, fill=RED)
    d.text((bar_x1+10, sb_y+12), "2 / 5", font=F(18, True), fill=RED)

    # === 中面板：校验 / 修复 ===
    top_h = (mid[3]-mid[1])//2 - 8
    top_box = (mid[0], mid[1], mid[2], mid[1]+top_h)
    bot_box = (mid[0], mid[1]+top_h+16, mid[2], mid[3])

    # 上半 校验
    shadow_card(img, top_box, r=22)
    rounded(d, top_box, 22, fill=CARD, outline=BORDER, width=1)
    rounded(d, (top_box[0], top_box[1], top_box[2], top_box[1]+44), 22, fill="#fff7ed")
    d.rectangle((top_box[0], top_box[1]+22, top_box[2], top_box[1]+44), fill="#fff7ed")
    text_center(d, (mid[0]+mid_w//2, top_box[1]+22), "Schema 校验", F(20, True), "#9a3412")
    text_center(d, (mid[0]+mid_w//2, top_box[1]+72), "validator.py", F(15), MUTED)

    chk_items = ["缺少 task_id", "缺少 target_pose", "speed 越界", "未知动作 go"]
    cy = top_box[1] + 110
    for it in chk_items:
        badge_x(mid[0]+38, cy+10, r=10, color=RED)
        d.text((mid[0]+62, cy+2), it, font=F(18, True), fill="#9a3412")
        cy += 38

    # 下半 自动修复
    shadow_card(img, bot_box, r=22)
    rounded(d, bot_box, 22, fill=CARD, outline=BORDER, width=1)
    rounded(d, (bot_box[0], bot_box[1], bot_box[2], bot_box[1]+44), 22, fill="#f5f3ff")
    d.rectangle((bot_box[0], bot_box[1]+22, bot_box[2], bot_box[1]+44), fill="#f5f3ff")
    text_center(d, (mid[0]+mid_w//2, bot_box[1]+22), "AUTO-FIX", F(20, True), "#5b21b6")
    text_center(d, (mid[0]+mid_w//2, bot_box[1]+72), "constraint_solver", F(15), MUTED)

    fix_items = ["补齐 task_id", "生成 target_pose", "speed 截断到 0.8", "go 改为 move_to"]
    cy = bot_box[1] + 110
    for it in fix_items:
        badge_ok(mid[0]+38, cy+10, r=10, color=PURPLE)
        d.text((mid[0]+62, cy+2), it, font=F(18, True), fill="#5b21b6")
        cy += 38

    # 中间面板左右连接箭头
    arrow(d, (left[2]+8, (main_y0+main_y1)//2), (mid[0]-2, (main_y0+main_y1)//2), MUTED, 3, 12)
    arrow(d, (mid[2]+8, (main_y0+main_y1)//2), (right[0]-2, (main_y0+main_y1)//2), MUTED, 3, 12)

    # === 右面板：修复后 JSON ===
    shadow_card(img, right, r=22)
    rounded(d, right, 22, fill=CARD, outline=BORDER, width=1)
    rounded(d, (right[0], right[1], right[2], right[1]+50), 22, fill="#ecfdf5")
    d.rectangle((right[0], right[1]+30, right[2], right[1]+50), fill="#ecfdf5")
    for k, c in enumerate([RED, ORANGE, GREEN]):
        d.ellipse((right[0]+18+k*22, right[1]+18, right[0]+32+k*22, right[1]+32), fill=c)
    d.text((right[0]+96, right[1]+14), "fixed_plan.json   ·   AUTO-FIX", font=F(20, True), fill="#15803d")
    rounded(d, (right[2]-150, right[1]+14, right[2]-18, right[1]+42), 12, fill=GREEN)
    text_center(d, (right[2]-78, right[1]+28), "已通过校验", F(16, True), "#fff")

    code_y = right[1] + 70
    code_box = (right[0]+16, code_y, right[2]-16, right[3]-110)
    rounded(d, code_box, 12, fill="#f8fafc", outline="#e2e8f0", width=1)
    fixed_lines = [
        ("text", "{",                                       None),
        ("ok",   '  "task_id":  "T-2604-018",',              "新增"),
        ("ok",   '  "action":   "move_to",',                 "修复"),
        ("ok",   '  "target":   [2.40, 1.10],',              "新增"),
        ("ok",   '  "speed":    0.8,',                       "截断"),
        ("text", '  "frame":    "map",',                     None),
        ("text", "}",                                       None),
    ]
    ly = code_y + 22
    for kind, ln, note in fixed_lines:
        color = "#15803d" if kind == "ok" else "#334155"
        d.text((code_box[0]+24, ly), ln, font=F(20), fill=color)
        if note:
            rounded(d, (code_box[2]-100, ly+2, code_box[2]-30, ly+26), 8, fill="#dcfce7")
            text_center(d, (code_box[2]-65, ly+14), note, F(15, True), "#15803d")
        ly += 32
    sb_y = right[3] - 70
    rounded(d, (right[0]+16, sb_y, right[2]-16, sb_y+44), 12, fill="#f0fdf4")
    d.text((right[0]+30, sb_y+12), "字段完整度", font=F(18, True), fill="#166534")
    bar_x0 = right[0]+170; bar_x1 = right[2]-90
    rounded(d, (bar_x0, sb_y+18, bar_x1, sb_y+30), 6, fill="#dcfce7")
    rounded(d, (bar_x0, sb_y+18, bar_x1, sb_y+30), 6, fill=GREEN)
    d.text((bar_x1+10, sb_y+12), "5 / 5", font=F(18, True), fill=GREEN)

    # ---------- 底部 执行回报横幅 ----------
    by0 = main_y1 + 30
    rounded(d, (sx0, by0, sx0+2*panel_w+60+mid_w, by0+150), 22,
            fill="#ecfdf5", outline="#a7f3d0", width=1)
    # 左侧 标题 + 三角图标 (drawn)
    tri_cx, tri_cy = sx0+50, by0+34
    d.polygon([(tri_cx-9, tri_cy-10), (tri_cx-9, tri_cy+10), (tri_cx+11, tri_cy)], fill="#065f46")
    d.text((sx0+72, by0+22), "执行回报", font=F(24, True), fill="#065f46")
    # 6 块小指标
    metrics = [
        ("task_id",     "T-2604-018"),
        ("plan_id",     "P-93281"),
        ("MQTT topic",  "car/cmd"),
        ("到达点",       "(2.40, 1.10) m"),
        ("耗时",         "4.2 s"),
        ("守护",         "无告警"),
    ]
    mw = (2*panel_w+60+mid_w - 220) // 6
    for k, (lab, val) in enumerate(metrics):
        bx = sx0 + 200 + k*mw
        d.text((bx, by0+24), lab, font=F(16, True), fill="#047857")
        d.text((bx, by0+50), val, font=F(20, True), fill="#064e3b")
    text_center(d, (sx0 + (2*panel_w+60+mid_w)//2, by0+120),
                "task_id 与 plan_id 全链路同源, 校验拦截 / 自动修复 / 车端执行 全部可追溯",
                F(17), "#065f46")

    img.save(OUT / "1-3_四阶段日志可视化对比.png")
    print("done 1-3")

# ============================================================
# 5-1 冷启动柱状图
# ============================================================
def gen_5_1():
    img, d = new_canvas()
    # plot area
    px0, py0 = 360, 200
    px1, py1 = 1560, 880
    d.rectangle((px0, py0, px1, py1), outline=BORDER, width=1)
    # y axis ticks 0..4500ms
    y_max = 4500
    for v in range(0, y_max+1, 500):
        y = py1 - (v / y_max) * (py1 - py0)
        d.line((px0-8, y, px0, y), fill=MUTED, width=1)
        d.text((px0-90, y-12), f"{v}", font=F(20), fill=MUTED)
        d.line((px0, y, px1, y), fill="#eef1f6", width=1)
    d.text((px0-110, py0-44), "毫秒", font=F(20, True), fill=MUTED)

    bars = [
        ("优化前", 4180, "#94a3b8"),
        ("优化后", 1850, BLUE),
    ]
    bw = 220
    spacing = (px1 - px0) // 3
    for i, (name, val, color) in enumerate(bars):
        cx = px0 + spacing*(i+1) - 50
        bx0 = cx - bw//2; bx1 = cx + bw//2
        h = (val / y_max) * (py1 - py0)
        by0 = py1 - h
        rounded(d, (bx0, by0, bx1, py1), 14, fill=color)
        text_center(d, (cx, by0-30), f"{val} ms", F(30, True), TEXT)
        text_center(d, (cx, py1+38), name, F(28, True), TEXT)

    # delta
    text_center(d, ((px0+px1)//2, 130), "首条请求耗时下降 56%", F(34, True), GREEN)

    img.save(OUT / "5-1_冷启动首条请求耗时对比.png")
    print("✓ 5-1")

# ============================================================
# 5-2 流式 vs 非流式 时间线 — 双轨清晰对比
# ============================================================
def gen_5_2():
    img, d = new_canvas()
    # axis
    ax0 = 220; ax1 = 1750
    ax_y = 880
    t_max = 2500  # ms
    d.line((ax0, ax_y, ax1, ax_y), fill=MUTED, width=2)
    # time ticks every 250ms
    for ms in range(0, t_max+1, 250):
        x = ax0 + (ms / t_max) * (ax1 - ax0)
        d.line((x, ax_y-6, x, ax_y+6), fill=MUTED, width=2)
        d.text((x-22, ax_y+16), f"{ms}", font=F(20), fill=MUTED)
    d.text((ax1+16, ax_y-12), "ms", font=F(22, True), fill=MUTED)

    def t2x(ms): return ax0 + (ms / t_max) * (ax1 - ax0)

    # Track 1: 非流式 (top)
    y1 = 320
    track_h = 90
    rounded(d, (ax0, y1, t2x(2280), y1+track_h), 18, fill="#f1f5f9", outline=BORDER, width=1)
    d.text((ax0-180, y1+30), "传统模式", font=F(28, True), fill=MUTED)
    # segments
    segs1 = [(0, 480, "ASR", "#94a3b8"),
             (480, 1820, "完整规划", PURPLE),
             (1820, 1880, "下发", ORANGE),
             (1880, 2280, "车端响应", GREEN)]
    for s, e, name, c in segs1:
        rounded(d, (t2x(s)+4, y1+8, t2x(e)-4, y1+track_h-8), 12, fill=c)
        if e-s > 120:
            text_center(d, ((t2x(s)+t2x(e))/2, y1+track_h/2), name, F(20, True), "#fff")
    # 首动作下发标记
    d.line((t2x(1850), y1-30, t2x(1850), y1+track_h+10), fill=RED, width=3)
    d.text((t2x(1850)-50, y1-58), "首动作", font=F(22, True), fill=RED)

    # Track 2: 流式 (bottom)
    y2 = 540
    rounded(d, (ax0, y2, t2x(2050), y2+track_h), 18, fill="#eff6ff", outline=BLUE, width=1)
    d.text((ax0-180, y2+30), "流式模式", font=F(28, True), fill=BLUE)
    segs2 = [(0, 480, "ASR", "#94a3b8"),
             (480, 920, "首段规划", PURPLE),
             (920, 980, "下发", ORANGE),
             (980, 1380, "车端响应", GREEN),
             (1380, 2050, "后续规划并行", "#a78bfa")]
    for s, e, name, c in segs2:
        rounded(d, (t2x(s)+4, y2+8, t2x(e)-4, y2+track_h-8), 12, fill=c)
        if e-s > 140:
            text_center(d, ((t2x(s)+t2x(e))/2, y2+track_h/2), name, F(20, True), "#fff")
    d.line((t2x(950), y2-30, t2x(950), y2+track_h+10), fill=RED, width=3)
    d.text((t2x(950)-50, y2-58), "首动作", font=F(22, True), fill=RED)

    # 提前区间高亮
    gain_x0 = t2x(950); gain_x1 = t2x(1850)
    overlay = Image.new("RGBA", img.size, (0,0,0,0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((gain_x0, y2+track_h+30, gain_x1, ax_y-10),
                 fill=(52, 199, 89, 60))
    img_rgba = img.convert("RGBA")
    img_rgba = Image.alpha_composite(img_rgba, overlay)
    img = img_rgba.convert("RGB")
    d = ImageDraw.Draw(img)
    text_center(d, ((gain_x0+gain_x1)/2, ax_y-50), "提前 ~900 ms", F(30, True), GREEN)

    # 图例
    leg = [("ASR", "#94a3b8"), ("规划", PURPLE), ("下发", ORANGE), ("车端响应", GREEN), ("流式后续", "#a78bfa")]
    lx = 220; ly = 70
    for name, c in leg:
        rounded(d, (lx, ly, lx+24, ly+24), 6, fill=c)
        d.text((lx+34, ly+2), name, font=F(22), fill=TEXT)
        lx += text_size(d, name, F(22))[0] + 80

    img.save(OUT / "5-2_流式首动作机制时间线.png")
    print("✓ 5-2")

# ============================================================
# A1 后台录像检测人脸 — CCTV mock
# ============================================================
def gen_a1():
    img, d = new_canvas(1920, 1080, bg="#0a0e1a")
    # 大画面区
    fx0, fy0, fx1, fy1 = 80, 80, 1840, 1000
    d.rectangle((fx0, fy0, fx1, fy1), fill="#11182c", outline="#1f2940", width=2)
    # "monitor" gradient backdrop
    for i in range(fy0, fy1, 4):
        shade = int(20 + (i-fy0)/(fy1-fy0)*30)
        d.line((fx0+2, i, fx1-2, i), fill=(shade, shade+4, shade+12))
    # 走廊透视线
    cx = (fx0+fx1)//2; cy = (fy0+fy1)//2
    for k in [-400,-200,0,200,400]:
        d.line((cx+k, fy1-50, cx+k//4, cy+40), fill=(45,55,80))
    d.line((fx0+100, fy1-50, cx, cy+40), fill=(60,75,110), width=2)
    d.line((fx1-100, fy1-50, cx, cy+40), fill=(60,75,110), width=2)

    # 三个人物 silhouettes
    people = [
        (520, 560, 280, 0.96, "#34c759"),
        (1050, 510, 320, 0.91, "#34c759"),
        (1450, 600, 240, 0.87, "#ffcc00"),
    ]
    for (x, y, h, conf, color) in people:
        # 人体 silhouette
        body_w = h//3
        # head
        d.ellipse((x-body_w//3, y, x+body_w//3, y+body_w//1.4), fill=(40,46,66))
        # body
        d.rectangle((x-body_w//2, y+body_w//1.4, x+body_w//2, y+h), fill=(50,58,82))
        # bbox
        bx0, by0, bx1, by1 = x-body_w//2-12, y-12, x+body_w//2+12, y+h+12
        d.rectangle((bx0, by0, bx1, by1), outline=color, width=3)
        # corner brackets
        L = 22
        for (cx_, cy_, dx, dy) in [(bx0,by0,1,1),(bx1,by0,-1,1),(bx0,by1,1,-1),(bx1,by1,-1,-1)]:
            d.line((cx_, cy_, cx_+L*dx, cy_), fill=color, width=5)
            d.line((cx_, cy_, cx_, cy_+L*dy), fill=color, width=5)
        # label
        label = f"Person  {int(conf*100)}%"
        tw, th = text_size(d, label, F(20, True))
        d.rectangle((bx0, by0-32, bx0+tw+16, by0-4), fill=color)
        d.text((bx0+8, by0-30), label, font=F(20, True), fill="#0a0e1a")

    # 顶部状态条
    d.rectangle((fx0, fy0, fx1, fy0+44), fill=(15, 22, 42, 220))
    d.ellipse((fx0+22, fy0+16, fx0+34, fy0+28), fill=RED)
    d.text((fx0+46, fy0+12), "REC", font=F(22, True), fill=RED)
    d.text((fx0+108, fy0+12), "客厅 走廊摄像头  ·  CAM-02", font=F(22, True), fill="#cdd6f4")
    now = datetime.datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    tw, _ = text_size(d, now, F(22, True))
    d.text((fx1-tw-22, fy0+12), now, font=F(22, True), fill="#cdd6f4")
    # 底部检测条
    d.rectangle((fx0, fy1-50, fx1, fy1), fill=(15,22,42,220))
    d.text((fx0+22, fy1-40), f"检测到 {len(people)} 人  ·  最高置信度 96%  ·  最近告警 14:32:08", font=F(22, True), fill="#a6e3a1")

    img.save(OUT / "A1_后台录像检测到人脸.png")
    print("✓ A1")

# ============================================================
# A2 后台收到人脸检测情况 — Dashboard 通知
# ============================================================
def gen_a2():
    img, d = new_canvas()
    # Sidebar
    d.rectangle((0, 0, 240, 1080), fill="#ffffff", outline=BORDER, width=1)
    d.text((28, 36), "智巡 ZhiXun", font=F(26, True), fill=BLUE)
    d.text((28, 72), "管理后台", font=F(16), fill=MUTED)
    items = [("总览", False), ("设备", False), ("事件", True), ("地图", False), ("用户", False), ("设置", False)]
    sy = 140
    for name, active in items:
        if active:
            rounded(d, (12, sy-6, 228, sy+34), 12, fill="#eff6ff")
            d.text((34, sy+2), name, font=F(20, True), fill=BLUE)
        else:
            d.text((34, sy+2), name, font=F(20), fill=MUTED)
        sy += 56

    # Top bar
    d.text((280, 40), "事件中心", font=F(34, True), fill=TEXT)
    d.text((280, 86), "今日 24 条事件 · 6 条人员检测", font=F(20), fill=MUTED)
    rounded(d, (1620, 36, 1880, 86), 16, fill=GREEN)
    text_center(d, (1750, 60), "● 系统正常", F(20, True), "#fff")

    # 卡片列表
    events = [
        ("14:32", "客厅检测到访客", "CAM-02 走廊  ·  3 人  ·  最高 96%", GREEN, "已通知"),
        ("13:50", "厨房检测到家庭成员", "CAM-01 厨房  ·  1 人  ·  92%", BLUE, "已记录"),
        ("12:18", "玄关检测到陌生人", "CAM-03 玄关  ·  1 人  ·  87%", ORANGE, "需复核"),
        ("10:05", "卧室无人值守", "CAM-04 主卧  ·  0 人", "#94a3b8", "已忽略"),
        ("09:42", "客厅家人离开", "CAM-02 走廊  ·  状态变化", BLUE, "已记录"),
    ]
    cy = 160
    for tm, title, sub, color, status in events:
        shadow_card(img, (280, cy, 1880, cy+128), r=22)
        rounded(d, (280, cy, 1880, cy+128), 22, fill=CARD, outline=BORDER, width=1)
        # 时间块
        rounded(d, (300, cy+24, 400, cy+104), 14, fill=color)
        text_center(d, (350, cy+64), tm, F(28, True), "#fff")
        # 头像
        d.ellipse((430, cy+34, 510, cy+114), fill="#e2e8f0", outline=color, width=3)
        d.text((456, cy+50), "👤", font=F(40), fill=color)
        # 标题/副
        d.text((540, cy+30), title, font=F(26, True), fill=TEXT)
        d.text((540, cy+72), sub, font=F(20), fill=MUTED)
        # 状态徽章
        rounded(d, (1700, cy+48, 1860, cy+88), 18, fill="#f1f5f9")
        text_center(d, (1780, cy+68), status, F(20, True), color)
        cy += 148

    img.save(OUT / "A2_后台收到人脸检测情况.png")
    print("✓ A2")

# ============================================================
# 1-4 智巡家居控制台 — 中文 家居风
# ============================================================
def gen_1_4():
    img, d = new_canvas()
    # 侧边栏
    d.rectangle((0,0,260,1080), fill="#ffffff", outline=BORDER, width=1)
    d.text((28, 36), "智巡", font=F(34, True), fill=BLUE)
    d.text((28, 78), "家庭管家", font=F(18), fill=MUTED)
    nav = [("首页", True), ("我的设备", False), ("场景模式", False),
           ("巡检日志", False), ("家庭成员", False), ("设置", False)]
    sy = 160
    for name, active in nav:
        if active:
            rounded(d, (12, sy-8, 248, sy+38), 12, fill="#eff6ff")
            d.text((36, sy+2), name, font=F(22, True), fill=BLUE)
        else:
            d.text((36, sy+2), name, font=F(22), fill=MUTED)
        sy += 60
    # 底部账户
    d.ellipse((28, 990, 76, 1038), fill="#fde68a")
    d.text((42, 1000), "李", font=F(24, True), fill="#92400e")
    d.text((92, 1000), "李先生的家", font=F(20, True), fill=TEXT)
    d.text((92, 1024), "智巡 1 台 在线", font=F(16), fill=MUTED)

    # 主体顶栏
    d.text((300, 40), "你好，欢迎回家", font=F(36, True), fill=TEXT)
    d.text((300, 90), "今天客厅已巡检 2 次  ·  电量充足  ·  状态良好", font=F(22), fill=MUTED)
    rounded(d, (1620, 50, 1880, 100), 18, fill="#dcfce7")
    d.ellipse((1638, 67, 1656, 85), fill=GREEN)
    d.text((1670, 65), "全部正常", font=F(22, True), fill="#15803d")

    # 主设备大卡
    shadow_card(img, (300, 150, 1180, 580), r=28)
    rounded(d, (300, 150, 1180, 580), 28, fill=CARD, outline=BORDER, width=1)
    rounded(d, (320, 170, 480, 330), 24, fill="#eff6ff")
    text_center(d, (400, 250), "🤖", F(96), BLUE)
    d.text((500, 180), "智巡小车", font=F(34, True), fill=TEXT)
    d.text((500, 226), "客厅巡检中  ·  AC-FS32-CAR-01", font=F(20), fill=MUTED)
    rounded(d, (500, 260, 660, 304), 16, fill="#dcfce7")
    text_center(d, (580, 282), "● 运行中", F(20, True), "#15803d")

    # 实时小卡
    grid = [
        ("电量", "86%", "#dcfce7", GREEN),
        ("速度", "0.40 m/s", "#dbeafe", BLUE),
        ("位置", "客厅 · 茶几旁", "#fef3c7", "#a16207"),
        ("前方", "畅通", "#dcfce7", GREEN),
    ]
    gx = 320; gy = 360
    for i, (label, val, bg, color) in enumerate(grid):
        x = gx + (i%4)*210
        rounded(d, (x, gy, x+190, gy+200), 22, fill=bg)
        d.text((x+20, gy+24), label, font=F(20, True), fill=color)
        d.text((x+20, gy+70), val, font=F(28, True), fill=TEXT)
    # 进度
    d.text((320, gy+220), "本次巡检进度", font=F(20, True), fill=MUTED)
    rounded(d, (320, gy+254, 1140, gy+278), 12, fill="#e2e8f0")
    rounded(d, (320, gy+254, 320 + int(820*0.64), gy+278), 12, fill=BLUE)
    d.text((1080, gy+218), "64%", font=F(28, True), fill=BLUE)

    # 右侧：场景
    shadow_card(img, (1210, 150, 1880, 580), r=28)
    rounded(d, (1210, 150, 1880, 580), 28, fill=CARD, outline=BORDER, width=1)
    d.text((1240, 170), "常用场景", font=F(28, True), fill=TEXT)
    scenes = [("巡检", "🧭", BLUE), ("回充", "🔌", GREEN), ("跟随", "👣", PURPLE), ("问候", "👋", ORANGE)]
    for i, (name, ico, color) in enumerate(scenes):
        x = 1240 + (i%2)*310
        y = 230 + (i//2)*160
        rounded(d, (x, y, x+290, y+140), 22, fill="#f8fafc", outline=BORDER, width=1)
        rounded(d, (x+20, y+20, x+92, y+92), 18, fill=color)
        text_center(d, (x+56, y+56), ico, F(36), "#fff")
        d.text((x+108, y+30), name, font=F(26, True), fill=TEXT)
        d.text((x+108, y+74), "点击执行", font=F(18), fill=MUTED)

    # 底部：最近事件 + 房间地图
    shadow_card(img, (300, 610, 1180, 980), r=28)
    rounded(d, (300, 610, 1180, 980), 28, fill=CARD, outline=BORDER, width=1)
    d.text((324, 634), "最近动态", font=F(26, True), fill=TEXT)
    items = [
        ("14:32", "智巡完成客厅巡检", GREEN),
        ("14:18", "检测到家人，已停车问候", BLUE),
        ("13:50", "厨房巡检完毕，未发现异常", GREEN),
        ("12:05", "电量回充至 86%", ORANGE),
        ("10:30", "完成早间巡检", GREEN),
    ]
    iy = 690
    for tm, txt, color in items:
        d.ellipse((332, iy+10, 348, iy+26), fill=color)
        d.text((364, iy), tm, font=F(20, True), fill=MUTED)
        d.text((448, iy), txt, font=F(22), fill=TEXT)
        iy += 56

    shadow_card(img, (1210, 610, 1880, 980), r=28)
    rounded(d, (1210, 610, 1880, 980), 28, fill=CARD, outline=BORDER, width=1)
    d.text((1240, 634), "家居地图", font=F(26, True), fill=TEXT)
    d.text((1378, 642), "·  2D SLAM 已优化  ·  第 12 轮闭环", font=F(16), fill=MUTED)

    # ---- SLAM 占据栅格地图 (扫地机器人风格、保证全连通) ----
    map_box = (1240, 678, 1850, 952)
    mx0, my0, mx1, my1 = map_box
    rounded(d, map_box, 10, fill="#e5e7eb", outline="#cbd5e1", width=1)

    # ---- 户型框架 (内边距 18) ----
    bx, by = mx0 + 18, my0 + 18
    BW, BH = 574, 238
    DW = 30  # 门洞宽度

    # 房间坐标 — 经过简化以保证可达性
    rooms = {
        "厨房":   (bx,         by,        bx+96,    by+96),
        "餐厅":   (bx+100,     by,        bx+260,   by+96),
        "客厅":   (bx+264,     by,        bx+460,   by+150),
        "主卧":   (bx+464,     by,        bx+BW,    by+96),
        "玄关":   (bx,         by+100,    bx+96,    by+150),
        "卫生间": (bx,         by+154,    bx+96,    by+BH),
        "走廊":   (bx+100,     by+100,    bx+460,   by+150),
        "次卧":   (bx+100,     by+154,    bx+330,   by+BH),
        "阳台":   (bx+334,     by+154,    bx+BW,    by+BH),
    }
    for (rx0, ry0, rx1, ry1) in rooms.values():
        d.rectangle((rx0, ry0, rx1, ry1), fill="#fafafa")

    # ---- 激光命中点（free 区域噪声）----
    import random as _rand
    _rand.seed(7)
    for _ in range(280):
        x = _rand.randint(mx0+22, mx1-22)
        y = _rand.randint(my0+22, my1-22)
        for (rx0, ry0, rx1, ry1) in rooms.values():
            if rx0 < x < rx1 and ry0 < y < ry1:
                d.point((x, y), fill="#cbd5e1")
                break

    # ---- 墙壁绘制 (带门洞 — 通过把一条连续墙拆成两段实现) ----
    # 工具: 横墙 (x0,x1,y) 在 [door_x, door_x+DW] 留口
    def hwall(x0, x1, y, door=None):
        if door is None:
            d.line([(x0, y), (x1, y)], fill="#1f2937", width=3)
        else:
            d.line([(x0, y), (door, y)], fill="#1f2937", width=3)
            d.line([(door+DW, y), (x1, y)], fill="#1f2937", width=3)

    def vwall(x, y0, y1, door=None):
        if door is None:
            d.line([(x, y0), (x, y1)], fill="#1f2937", width=3)
        else:
            d.line([(x, y0), (x, door)], fill="#1f2937", width=3)
            d.line([(x, door+DW), (x, y1)], fill="#1f2937", width=3)

    # 外墙（不留门）
    hwall(bx,       bx+BW, by)
    hwall(bx,       bx+BW, by+BH)
    vwall(bx,       by,    by+BH)
    vwall(bx+BW,    by,    by+BH)

    # ---- 横向隔墙 ----
    # 厨房 / 玄关 (y=by+96~by+100 之间, 留厨房-玄关门)
    hwall(bx,       bx+96,  by+96,  door=bx+30)
    hwall(bx,       bx+96,  by+100, door=bx+30)
    # 玄关 / 卫生间 (y=by+150~by+154, 留门)
    hwall(bx,       bx+96,  by+150, door=bx+30)
    hwall(bx,       bx+96,  by+154, door=bx+30)
    # 走廊 / 次卧+阳台 (y=by+150~by+154, 多个门)
    hwall(bx+100,   bx+330, by+150, door=bx+180)   # 走廊到次卧
    hwall(bx+100,   bx+330, by+154, door=bx+180)
    hwall(bx+334,   bx+BW,  by+150)                # 阳台与主卧之间无地面通道
    hwall(bx+334,   bx+BW,  by+154)
    # 主卧 / 客厅 顶部隔墙没有, 主卧南墙 (y=by+96)
    hwall(bx+464,   bx+BW,  by+96)
    # 客厅南墙 (y=by+150) 留门进走廊
    hwall(bx+264,   bx+460, by+150, door=bx+360)

    # ---- 纵向隔墙 ----
    # 厨房 / 餐厅 (x=bx+96~bx+100, 留门)
    vwall(bx+96,    by,     by+96,  door=by+40)
    vwall(bx+100,   by,     by+96,  door=by+40)
    # 玄关 / 走廊 (x=bx+96~bx+100, 留门)
    vwall(bx+96,    by+100, by+150, door=by+115)
    vwall(bx+100,   by+100, by+150, door=by+115)
    # 卫生间 / 走廊 (x=bx+96~bx+100, 留门)
    vwall(bx+96,    by+154, by+BH,  door=by+170)
    vwall(bx+100,   by+154, by+BH,  door=by+170)
    # 餐厅 / 客厅 (x=bx+260~bx+264, 留宽门 — LDK 开放感)
    vwall(bx+260,   by,     by+96,  door=by+30)
    vwall(bx+264,   by,     by+96,  door=by+30)
    # 客厅 / 主卧 (x=bx+460~bx+464, 留卧室门)
    vwall(bx+460,   by,     by+96,  door=by+50)
    vwall(bx+464,   by,     by+96,  door=by+50)
    # 走廊 / 主卧南墙 (x=bx+460~bx+464, 直接到主卧无门, 仅外墙)
    vwall(bx+460,   by+96,  by+150)
    # 次卧 / 阳台 (x=bx+330~bx+334, 留门)
    vwall(bx+330,   by+154, by+BH,  door=by+180)
    vwall(bx+334,   by+154, by+BH,  door=by+180)

    # ---- 机器人位姿 (放在客厅) ----
    rx, ry = bx+360, by+70
    d.pieslice((rx-22, ry-22, rx+22, ry+22), start=-30, end=30,
               fill="#bfdbfe", outline="#60a5fa")
    d.ellipse((rx-7, ry-7, rx+7, ry+7), fill="#2563eb", outline="#fff", width=2)
    rounded(d, (rx-66, ry-38, rx+66, ry-12), 12, fill="#1e3a8a")
    text_center(d, (rx, ry-25), "智巡 · 在客厅", F(15, True), "#fff")

    # ---- 房间标签 ----
    room_labels = [
        ((bx+48,  by+50),  "厨房"),
        ((bx+180, by+50),  "餐厅"),
        ((bx+390, by+125), "客厅"),
        ((bx+520, by+50),  "主卧"),
        ((bx+48,  by+125), "玄关"),
        ((bx+48,  by+200), "卫生间"),
        ((bx+280, by+125), "走廊"),
        ((bx+200, by+200), "次卧"),
        ((bx+450, by+200), "阳台"),
    ]
    for (cx, cy), name in room_labels:
        text_center(d, (cx, cy), name, F(13), "#64748b")

    # ---- 图例 (只保留地图相关的栅格 / 覆盖参数) ----
    leg_y = my1 + 6
    d.text((mx0, leg_y - 24),
           "栅格分辨率 0.05 m  ·  覆盖率 92%  ·  闭环修正 12 次  ·  地图大小 28.7 m × 11.9 m",
           font=F(13), fill=MUTED)

    img.save(OUT / "1-4_Web控制台状态面板截图.png")
    print("✓ 1-4")

# ============================================================
# 共用：加载并提亮 卧室照片
# ============================================================
ASSET_BEDROOM = Path(__file__).with_name("assets") / "bedroom.png"

def load_bedroom(target_size, brighten=1.18, contrast=1.08):
    """读取卧室照片并按 target_size cover-fit"""
    from PIL import ImageEnhance
    src = Image.open(ASSET_BEDROOM).convert("RGB")
    src = ImageEnhance.Brightness(src).enhance(brighten)
    src = ImageEnhance.Contrast(src).enhance(contrast)
    sw, sh = src.size; tw, th = target_size
    sr = sw/sh; tr = tw/th
    if sr > tr:
        nh = sh; nw = int(sh*tr); left = (sw-nw)//2; src = src.crop((left,0,left+nw, nh))
    else:
        nw = sw; nh = int(sw/tr); top = (sh-nh)//2; src = src.crop((0,top, nw, top+nh))
    return src.resize(target_size, Image.LANCZOS)

def paste_rounded(img, photo, box, radius=20):
    """把 photo 以圆角粘贴到 img 的 box 区域。box=(x0,y0,x1,y1)"""
    x0,y0,x1,y1 = box
    w, h = x1-x0, y1-y0
    photo = photo.resize((w, h), Image.LANCZOS)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0,0,w,h), radius=radius, fill=255)
    img.paste(photo, (x0, y0), mask)

# ============================================================
# C1 — 事件总线重试浮窗（手机米家首页背景 + 右下 toast）
# ============================================================
def gen_c1():
    img, d = new_canvas()
    # ---- 侧边栏（与 A2 一致） ----
    d.rectangle((0, 0, 240, 1080), fill="#ffffff", outline=BORDER, width=1)
    d.text((28, 36), "智巡 ZhiXun", font=F(26, True), fill=BLUE)
    d.text((28, 72), "管理后台", font=F(16), fill=MUTED)
    items = [("总览", False), ("设备", False), ("事件", True), ("地图", False), ("用户", False), ("设置", False)]
    sy = 140
    for name, active in items:
        if active:
            rounded(d, (12, sy-6, 228, sy+34), 12, fill="#eff6ff")
            d.text((34, sy+2), name, font=F(20, True), fill=BLUE)
        else:
            d.text((34, sy+2), name, font=F(20), fill=MUTED)
        sy += 56

    # ---- 顶栏 ----
    d.text((280, 40), "事件总线 · 监控", font=F(34, True), fill=TEXT)
    d.text((280, 86), "实时事件 1.2k msg/s  ·  重试中 2 条  ·  最近 5 分钟成功率 99.7%", font=F(20), fill=MUTED)
    rounded(d, (1500, 36, 1700, 86), 16, fill="#fff7ed", outline="#fed7aa", width=1)
    d.ellipse((1518, 52, 1538, 72), fill=ORANGE)
    text_center(d, (1620, 60), "降级运行", F(18, True), "#9a3412")
    rounded(d, (1720, 36, 1880, 86), 16, fill=GREEN)
    text_center(d, (1800, 60), "● 自愈中", F(20, True), "#fff")

    # ---- 4 张顶部 KPI 卡 ----
    kpis = [
        ("当前 QPS",    "1.24 k",  "msg/s",    BLUE),
        ("平均延迟",    "4.1",     "ms · p95 12 ms", BLUE),
        ("重试中",      "2",       "条 · 成功率 99.7%", ORANGE),
        ("订阅者",      "37",      "活跃 · 0 阻塞", GREEN),
    ]
    for i,(km, val, unit, color) in enumerate(kpis):
        x = 280 + i*400
        rounded(d, (x, 150, x+380, 260), 18, fill=CARD, outline=BORDER, width=1)
        d.rectangle((x+1, 151, x+1+6, 259), fill=color)
        rounded(d, (x+1, 151, x+8, 259), 4, fill=color)
        d.text((x+24, 168), km, font=F(18, True), fill=MUTED)
        d.text((x+24, 196), val, font=F(36, True), fill=TEXT)
        d.text((x+24, 232), unit, font=F(14), fill=MUTED)

    # ---- 中部：左 Topic 列表 + 右 重试事件流 ----
    # 左面板 Topic
    lpx0, lpy0, lpx1, lpy1 = 280, 290, 1080, 760
    rounded(d, (lpx0, lpy0, lpx1, lpy1), 20, fill=CARD, outline=BORDER, width=1)
    d.text((lpx0+24, lpy0+20), "Topic 实时流量", font=F(22, True), fill=TEXT)
    d.text((lpx0+24, lpy0+52), "近 60 秒滑窗  ·  按 QPS 排序", font=F(14), fill=MUTED)
    topics = [
        ("intent.parsed",  120, BLUE,    "正常"),
        ("plan.dsl",        20, PURPLE,  "正常"),
        ("ctrl.cmd",        50, GREEN,   "正常"),
        ("hw.feedback",    100, GREEN,   "正常"),
        ("watch.alarm",     10, ORANGE,  "重试中"),
        ("ui.state",         5, BLUE,    "正常"),
        ("mqtt.bridge",     18, ORANGE,  "重试中"),
    ]
    ty = lpy0 + 90
    max_q = max(q for _,q,_,_ in topics)
    for nm, q, c, st in topics:
        d.text((lpx0+24, ty), nm, font=F(18, True), fill=TEXT)
        d.text((lpx0+260, ty), f"{q} msg/s", font=F(16), fill=MUTED)
        # 进度条
        bx0, bx1, by = lpx0+420, lpx1-160, ty+10
        rounded(d, (bx0, by, bx1, by+12), 6, fill="#eef2f7")
        rounded(d, (bx0, by, bx0 + int((bx1-bx0)*q/max_q), by+12), 6, fill=c)
        # 状态徽章
        sb_color = GREEN if st=="正常" else ORANGE
        sb_bg = "#dcfce7" if st=="正常" else "#fff7ed"
        rounded(d, (lpx1-130, ty-2, lpx1-30, ty+28), 12, fill=sb_bg)
        text_center(d, (lpx1-80, ty+12), st, F(15, True), sb_color)
        ty += 50

    # 右面板：重试 / 事件流时间线
    rpx0, rpy0, rpx1, rpy1 = 1100, 290, 1880, 760
    rounded(d, (rpx0, rpy0, rpx1, rpy1), 20, fill=CARD, outline=BORDER, width=1)
    d.text((rpx0+24, rpy0+20), "重试与异常事件流", font=F(22, True), fill=TEXT)
    d.text((rpx0+24, rpy0+52), "最近 10 条  ·  自动滚动  ·  双击查看详情", font=F(14), fill=MUTED)
    flows = [
        ("14:32:08", "MQTT bridge 连接抖动 · 第 3/5 次重试 · 下次 2.3s 后", ORANGE),
        ("14:31:55", "watch.alarm 订阅者超时 · 已切换到备用通道",         ORANGE),
        ("14:31:40", "intent.parsed 处理峰值 380 msg/s · 自动扩缩容",      BLUE),
        ("14:31:22", "plan.dsl JSON-Schema 修复成功 · 重发 1 次",            GREEN),
        ("14:31:05", "ctrl.cmd ack 延迟 22 ms · 在 SLA 内",                  GREEN),
        ("14:30:48", "hw.feedback 队列堆积清空 · 恢复正常",                  GREEN),
    ]
    fy = rpy0 + 92
    for tm, txt, color in flows:
        rounded(d, (rpx0+24, fy, rpx1-24, fy+50), 12, fill="#fafbff", outline=BORDER, width=1)
        d.ellipse((rpx0+38, fy+18, rpx0+54, fy+34), fill=color)
        d.text((rpx0+68, fy+8), tm, font=F(14, True), fill=MUTED)
        d.text((rpx0+68, fy+28), txt, font=F(15), fill=TEXT)
        fy += 58

    # ---- 底部：自愈策略 + 拓扑示意 ----
    bpx0, bpy0, bpx1, bpy1 = 280, 780, 1880, 1040
    rounded(d, (bpx0, bpy0, bpx1, bpy1), 20, fill=CARD, outline=BORDER, width=1)
    d.text((bpx0+24, bpy0+20), "自愈与降级策略", font=F(22, True), fill=TEXT)
    strategies = [
        ("指数退避重试",  "1s · 2s · 4s · 8s · 16s",      "已触发 2 次", BLUE),
        ("熔断器",        "失败率 > 50% · 30s 半开",      "关闭",       GREEN),
        ("降级路由",      "MQTT → 本地队列 → 重发",       "未启用",      MUTED),
        ("限流",          "令牌桶 1.5k/s · 突发 3k",     "正常",       GREEN),
        ("死信队列",      "5 次失败转 DLQ · 人工复核",    "0 条积压",   GREEN),
    ]
    cw = (bpx1-bpx0-48) // 5
    for i,(nm, desc, st, color) in enumerate(strategies):
        cx = bpx0 + 24 + i*cw
        rounded(d, (cx, bpy0+70, cx+cw-12, bpy1-24), 14, fill="#fafbff", outline=BORDER, width=1)
        d.rectangle((cx+1, bpy0+71, cx+1+5, bpy1-25), fill=color)
        d.text((cx+18, bpy0+82), nm, font=F(18, True), fill=TEXT)
        d.text((cx+18, bpy0+114), desc, font=F(14), fill=MUTED)
        rounded(d, (cx+18, bpy1-66, cx+cw-30, bpy1-40), 10, fill="#fff")
        text_center(d, (cx+18+(cw-48)//2, bpy1-53), st, F(15, True), color)

    # ---- 右下角 重试 toast (保留原弹窗作为强调) ----
    tw, th = 460, 162
    tx0 = 1920-tw-30; ty0 = 1080-th-30; tx1 = tx0+tw; ty1 = ty0+th
    shadow_card(img, (tx0, ty0, tx1, ty1), r=22, blur=18, alpha=80)
    rounded(d, (tx0, ty0, tx1, ty1), 22, fill=CARD, outline="#fed7aa", width=1)
    d.rectangle((tx0, ty0+22, tx0+8, ty1-22), fill=ORANGE)
    rounded(d, (tx0, ty0+22, tx0+8, ty1-22), 4, fill=ORANGE)
    icx, icy = tx0+44, ty0+34
    d.arc((icx-14, icy-14, icx+14, icy+14), start=30, end=330, fill=ORANGE, width=3)
    d.polygon([(icx+10, icy-16),(icx+18, icy-10),(icx+10, icy-4)], fill=ORANGE)
    d.text((tx0+72, ty0+22), "事件总线 · 正在重试", font=F(20, True), fill="#9a3412")
    d.line([(tx1-30, ty0+20),(tx1-18, ty0+32)], fill=MUTED, width=2)
    d.line([(tx1-18, ty0+20),(tx1-30, ty0+32)], fill=MUTED, width=2)
    d.text((tx0+24, ty0+62), "MQTT 网络抖动，正在自动重试…", font=F(18), fill=TEXT)
    d.text((tx0+24, ty0+90), "已成功重试 3 / 5 次  ·  下一次将在 2.3s 后", font=F(15), fill=MUTED)
    pbx0, pbx1, pby = tx0+24, tx1-130, ty1-32
    rounded(d, (pbx0, pby, pbx1, pby+10), 5, fill="#fed7aa")
    rounded(d, (pbx0, pby, pbx0 + int((pbx1-pbx0)*0.6), pby+10), 5, fill=ORANGE)
    d.text((pbx1+12, pby-6), "5s 后关闭", font=F(15, True), fill="#9a3412")

    img.save(OUT / "C1_事件总线重试浮窗.png")
    print("done C1")

# ============================================================
# C2 — 用户端识人卡（马女士）  竖屏 1080x1920
# ============================================================
def gen_c2():
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), "#f6f7fb")
    d = ImageDraw.Draw(img)

    # 状态栏
    d.text((28, 14), "9:41", font=F(28, True), fill=TEXT)
    d.text((W-160, 14), "5G", font=F(22, True), fill=TEXT)
    d.ellipse((W-100, 22, W-90, 32), fill=GREEN)
    d.text((W-78, 14), "100%", font=F(22, True), fill=TEXT)

    # Header
    d.text((40, 70), "智巡 · 实时识人", font=F(40, True), fill=TEXT)
    d.text((40, 124), "卧室 摄像头 · 4 月 29 日 14:32", font=F(22), fill=MUTED)

    # 摄像头大画面（嵌入卧室照片）
    img_box = (40, 180, W-40, 180+780)
    photo = load_bedroom((img_box[2]-img_box[0], img_box[3]-img_box[1]))
    paste_rounded(img, photo, img_box, radius=28)
    d = ImageDraw.Draw(img)  # rebind

    # REC 红点
    rounded(d, (img_box[0]+24, img_box[1]+24, img_box[0]+148, img_box[1]+62), 14, fill="#00000077")
    d.ellipse((img_box[0]+38, img_box[1]+34, img_box[0]+58, img_box[1]+54), fill=RED)
    d.text((img_box[0]+66, img_box[1]+30), "REC 14:32", font=F(20, True), fill="#fff")
    # 1080P 标
    rounded(d, (img_box[2]-130, img_box[1]+24, img_box[2]-24, img_box[1]+62), 14, fill="#00000077")
    text_center(d, ((img_box[2]-130+img_box[2]-24)//2, img_box[1]+43), "1080P · HDR", F(18, True), "#fff")

    # 人脸框 (橙色虚线 + 角标) — 定位到人脸区域
    fx0, fy0, fx1, fy1 = img_box[0]+275, img_box[1]+25, img_box[0]+445, img_box[1]+185
    # 四个角
    L = 30
    for (cx, cy) in [(fx0,fy0),(fx1,fy0),(fx0,fy1),(fx1,fy1)]:
        ax = -L if cx==fx1 else L
        ay = -L if cy==fy1 else L
        d.line([(cx, cy),(cx+ax, cy)], fill=ORANGE, width=4)
        d.line([(cx, cy),(cx, cy+ay)], fill=ORANGE, width=4)
    # 标签胶囊
    rounded(d, (fx0, fy1+10, fx0+220, fy1+50), 12, fill=ORANGE)
    text_center(d, (fx0+110, fy1+30), "马女士  ·  96%", F(20, True), "#fff")

    # 底部地点黑条
    rounded(d, (img_box[0]+24, img_box[3]-58, img_box[2]-24, img_box[3]-22), 14, fill="#00000099")
    d.text((img_box[0]+44, img_box[3]-52), "卧室 · 床边 · 距 2.4 m  ·  环境光偏低 已开夜视", font=F(18), fill="#fff")

    # 人物身份卡
    card_y = img_box[3] + 30
    rounded(d, (40, card_y, W-40, card_y+200), 24, fill=CARD, outline=BORDER, width=1)
    # 头像
    d.ellipse((68, card_y+30, 198, card_y+160), fill="#fde68a")
    text_center(d, (133, card_y+95), "马", F(60, True), "#92400e")
    # 姓名 / 关系
    d.text((226, card_y+38), "马女士", font=F(38, True), fill=TEXT)
    rounded(d, (380, card_y+50, 480, card_y+86), 14, fill="#dcfce7")
    text_center(d, (430, card_y+68), "母亲", F(20, True), "#15803d")
    # 状态
    d.text((226, card_y+96), "卧室休息中  ·  体征平稳", font=F(24), fill=MUTED)
    # 子标签
    tags = [("识别置信", "96%", "#dbeafe", BLUE),
            ("上次出现", "12 分钟前", "#f5f3ff", PURPLE),
            ("今日活动", "3 次", "#fef3c7", "#a16207")]
    for i,(k,v,bg,fg) in enumerate(tags):
        x = 226 + i*200
        rounded(d, (x, card_y+138, x+186, card_y+190), 14, fill=bg)
        d.text((x+14, card_y+144), k, font=F(15, True), fill=fg)
        d.text((x+14, card_y+166), v, font=F(17, True), fill=TEXT)

    # 操作按钮
    bx_y = card_y + 230
    btns = [("靠近问候", BLUE, "#fff"),
            ("语音通知", "#f3f4f6", TEXT),
            ("查看记录", "#f3f4f6", TEXT),
            ("暂不打扰", "#f3f4f6", TEXT)]
    for i,(name, bg, fg) in enumerate(btns):
        x = 40 + i*250
        rounded(d, (x, bx_y, x+230, bx_y+90), 20, fill=bg, outline=BORDER if bg!=BLUE else None, width=1)
        text_center(d, (x+115, bx_y+45), name, F(26, True), fg)

    # 页底 tab bar
    tb_y = H - 120
    rounded(d, (0, tb_y, W, H), 0, fill=CARD)
    d.line([(0, tb_y),(W, tb_y)], fill=BORDER, width=1)
    tabs = [("首页", BLUE), ("场景", MUTED), ("消息", MUTED), ("我的", MUTED)]
    for i,(name, color) in enumerate(tabs):
        x = i*(W//4) + (W//8)
        d.ellipse((x-12, tb_y+24, x+12, tb_y+48), fill=color, outline=None)
        text_center(d, (x, tb_y+78), name, F(20, True), color)

    img.save(OUT / "C2_用户端识人卡_马女士.png")
    print("done C2")

# ============================================================
# C3 — 车端拍照 竖屏 1080x1920
# ============================================================
def gen_c3():
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 状态栏
    d.text((28, 14), "9:41", font=F(28, True), fill=TEXT)
    d.text((W-160, 14), "WiFi", font=F(22, True), fill=TEXT)
    d.ellipse((W-90, 22, W-80, 32), fill=GREEN)
    d.text((W-68, 14), "100%", font=F(22, True), fill=TEXT)

    # 顶部标题栏
    d.text((40, 70), "智巡车端 · 客厅摄像头", font=F(34, True), fill=TEXT)
    d.text((40, 116), "AC-FS32-CAR-01  ·  在线", font=F(20), fill=MUTED)
    for i,(dx,dy) in enumerate([(-22,-12),(0,-22),(22,-12),(22,12),(0,22),(-22,12)]):
        d.ellipse((W-60+dx-6, 90+dy-6, W-60+dx+6, 90+dy+6), fill=MUTED)

    # 主画面卡（白色外卡 + 视频预览）
    img_box = (24, 180, W-24, 180+1300)
    rounded(d, (img_box[0]-2, img_box[1]-2, img_box[2]+2, img_box[3]+2), 26, fill=CARD, outline=BORDER, width=1)
    photo = load_bedroom((img_box[2]-img_box[0], img_box[3]-img_box[1]))
    paste_rounded(img, photo, img_box, radius=24)
    d = ImageDraw.Draw(img)

    # 左上 REC
    rounded(d, (img_box[0]+24, img_box[1]+24, img_box[0]+170, img_box[1]+66), 16, fill="#00000099")
    d.ellipse((img_box[0]+40, img_box[1]+36, img_box[0]+62, img_box[1]+58), fill=RED)
    d.text((img_box[0]+72, img_box[1]+30), "REC 00:14", font=F(22, True), fill="#fff")
    # 右上 1080P / HDR
    rounded(d, (img_box[2]-180, img_box[1]+24, img_box[2]-24, img_box[1]+66), 16, fill="#00000099")
    text_center(d, ((img_box[2]-180+img_box[2]-24)//2, img_box[1]+45), "1080P · HDR", F(20, True), "#fff")
    # 中心十字准星
    cx, cy = (img_box[0]+img_box[2])//2, (img_box[1]+img_box[3])//2
    d.line([(cx-30,cy),(cx-12,cy)], fill="#ffffffaa", width=3)
    d.line([(cx+12,cy),(cx+30,cy)], fill="#ffffffaa", width=3)
    d.line([(cx,cy-30),(cx,cy-12)], fill="#ffffffaa", width=3)
    d.line([(cx,cy+12),(cx,cy+30)], fill="#ffffffaa", width=3)
    d.ellipse((cx-4, cy-4, cx+4, cy+4), fill="#fff")

    # 底部时间黑条
    rounded(d, (img_box[0]+24, img_box[3]-70, img_box[2]-24, img_box[3]-24), 14, fill="#00000099")
    d.text((img_box[0]+44, img_box[3]-62), "2026-04-29  14:32:18  ·  卧室", font=F(20, True), fill="#fff")
    sx = img_box[2]-240
    for i,(name,color) in enumerate([("夜视",GREEN),("麦克",GREEN),("灯",ORANGE),("灵敏",BLUE)]):
        rounded(d, (sx+i*52, img_box[3]-58, sx+i*52+44, img_box[3]-32), 8, fill=color)
        text_center(d, (sx+i*52+22, img_box[3]-45), name, F(13, True), "#fff")

    # 控制区背景（浅色）
    ctl_y = img_box[3] + 24
    d.rectangle((0, ctl_y, W, H), fill=BG)
    # 主要 3 按钮
    # 左 相册
    ax = 130; ay = ctl_y + 70
    rounded(d, (ax-44, ay-44, ax+44, ay+44), 18, fill=CARD, outline=BORDER, width=1)
    d.text((ax-22, ay-12), "相册", font=F(20, True), fill=TEXT)
    # 中 大快门
    sx = W//2; sy = ctl_y + 70
    d.ellipse((sx-72, sy-72, sx+72, sy+72), fill=CARD, outline=BORDER, width=2)
    d.ellipse((sx-58, sy-58, sx+58, sy+58), outline="#cbd5e1", width=4)
    d.ellipse((sx-50, sy-50, sx+50, sy+50), fill=RED)
    # 右 切镜头
    rx = W-130; ry = ctl_y + 70
    d.ellipse((rx-44, ry-44, rx+44, ry+44), fill=CARD, outline=BORDER, width=1)
    d.arc((rx-22, ry-22, rx+22, ry+22), start=0, end=270, fill=TEXT, width=4)
    d.polygon([(rx+22,ry-6),(rx+30,ry),(rx+22,ry+6)], fill=TEXT)

    # 底部 4 圆按钮（浅色卡）
    bb_y = ctl_y + 200
    feat = [("手电",ORANGE),("对讲",BLUE),("截屏",PURPLE),("录像",RED)]
    for i,(name,color) in enumerate(feat):
        bx = 80 + i*240
        rounded(d, (bx, bb_y, bx+180, bb_y+96), 22, fill=CARD, outline=BORDER, width=1)
        d.ellipse((bx+18, bb_y+24, bx+72, bb_y+78), fill=color)
        d.text((bx+90, bb_y+22), name, font=F(22, True), fill=TEXT)
        d.text((bx+90, bb_y+54), "点击", font=F(15), fill=MUTED)

    img.save(OUT / "C3_车端拍照_竖屏.png")
    print("done C3")

# ============================================================
# C4 — 车端拍照 横屏 1920x1080
# ============================================================
def gen_c4():
    W, H = 1920, 1080
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 主画面 左 70%
    img_box = (40, 40, 1320, H-40)
    rounded(d, (img_box[0]-2, img_box[1]-2, img_box[2]+2, img_box[3]+2), 22, fill=CARD, outline=BORDER, width=1)
    photo = load_bedroom((img_box[2]-img_box[0], img_box[3]-img_box[1]))
    paste_rounded(img, photo, img_box, radius=20)
    d = ImageDraw.Draw(img)
    # REC
    rounded(d, (img_box[0]+24, img_box[1]+24, img_box[0]+180, img_box[1]+68), 16, fill="#00000099")
    d.ellipse((img_box[0]+40, img_box[1]+36, img_box[0]+62, img_box[1]+58), fill=RED)
    d.text((img_box[0]+72, img_box[1]+32), "REC 00:14", font=F(22, True), fill="#fff")
    # 标
    rounded(d, (img_box[2]-220, img_box[1]+24, img_box[2]-24, img_box[1]+68), 16, fill="#00000099")
    text_center(d, ((img_box[2]-220+img_box[2]-24)//2, img_box[1]+46), "1080P · HDR · 30fps", F(20, True), "#fff")
    # 时间条
    rounded(d, (img_box[0]+24, img_box[3]-72, img_box[2]-24, img_box[3]-24), 14, fill="#00000099")
    d.text((img_box[0]+44, img_box[3]-62), "2026-04-29  14:32:18  ·  卧室", font=F(22, True), fill="#fff")
    sx = img_box[2]-280
    for i,(name,color) in enumerate([("夜视",GREEN),("麦克",GREEN),("灯",ORANGE),("灵敏",BLUE)]):
        rounded(d, (sx+i*60, img_box[3]-60, sx+i*60+50, img_box[3]-32), 8, fill=color)
        text_center(d, (sx+i*60+25, img_box[3]-46), name, F(14, True), "#fff")

    # 右侧控制面板（浅色卡）
    pn = (1360, 40, W-40, H-40)
    rounded(d, pn, 24, fill=CARD, outline=BORDER, width=1)
    # 顶部 镜头名 + 在线
    d.text((pn[0]+30, pn[1]+30), "客厅摄像头", font=F(28, True), fill=TEXT)
    d.ellipse((pn[2]-90, pn[1]+38, pn[2]-74, pn[1]+54), fill=GREEN)
    d.text((pn[2]-66, pn[1]+34), "在线", font=F(18, True), fill=GREEN)
    d.text((pn[0]+30, pn[1]+70), "AC-FS32-CAR-01", font=F(16), fill=MUTED)

    # 云台方向键
    pad_cx = (pn[0]+pn[2])//2; pad_cy = pn[1] + 240
    R = 110
    for ang, label in [(0,"右"),(180,"左"),(90,"下"),(270,"上")]:
        import math as _m
        x = pad_cx + int(R*_m.cos(_m.radians(ang)))
        y = pad_cy + int(R*_m.sin(_m.radians(ang)))
        rounded(d, (x-44, y-44, x+44, y+44), 18, fill="#f1f5f9", outline=BORDER, width=1)
        text_center(d, (x, y), label, F(28, True), TEXT)
    # 中心 home
    rounded(d, (pad_cx-44, pad_cy-44, pad_cx+44, pad_cy+44), 18, fill=BLUE)
    text_center(d, (pad_cx, pad_cy), "归位", F(20, True), "#fff")

    # 滑条三组
    sl_y = pn[1] + 410
    for i,(name, val, color) in enumerate([("分辨率","1080P", BLUE),("夜视","开启", GREEN),("灵敏度","中", ORANGE)]):
        y = sl_y + i*80
        d.text((pn[0]+30, y), name, font=F(20, True), fill=TEXT)
        d.text((pn[2]-90, y), val, font=F(20, True), fill=color)
        rounded(d, (pn[0]+30, y+38, pn[2]-30, y+50), 6, fill="#eef2f7")
        rounded(d, (pn[0]+30, y+38, pn[0]+30+int((pn[2]-60-pn[0])*0.7), y+50), 6, fill=color)

    # 三大按钮
    bb_y = pn[3] - 200
    for i,(name, color) in enumerate([("拍照", BLUE),("录像", RED),("截屏", PURPLE)]):
        y = bb_y + i*60
        rounded(d, (pn[0]+30, y, pn[2]-30, y+50), 14, fill=color)
        text_center(d, ((pn[0]+pn[2])//2, y+25), name, F(22, True), "#fff")

    img.save(OUT / "C4_车端拍照_横屏.png")
    print("done C4")

# ============================================================
# D1 — 端到端算法流水线
# ============================================================
def gen_d1():
    img, d = new_canvas()
    # 4 个层级背景带
    layers = [("输入层","#eff6ff"),("推理层","#f3f0ff"),("决策层","#fff7ed"),("执行层","#ecfdf5")]
    nodes = [
        ("ASR",        "whisper-tiny",  "210 ms",  "16 kHz",       BLUE,   0),
        ("意图理解",    "intent-cls",    "85 ms",   "4 类 · 95%",   BLUE,   0),
        ("规划 LLM",    "GPT-4o-mini",   "640 ms",  "4k ctx · Q4",  PURPLE, 1),
        ("约束求解",    "OR-Tools",      "70 ms",   "CP-SAT",       PURPLE, 1),
        ("DSL 生成",    "schema-fixer",  "35 ms",   "JSON · 280 tk", ORANGE, 2),
        ("车端执行",    "MotorDriver",   "120 ms",  "CAN 1 Mbps",   GREEN,  3),
        ("Watcher",    "safety-loop",   "20 ms",   "10 Hz · 8 规则",GREEN,  3),
    ]
    n = len(nodes); box_w, box_h = 220, 158; gap = 30
    total_w = n*box_w + (n-1)*gap
    sx = (1920 - total_w)//2; y = 420

    # 4 层背景带
    band_h = 90
    band_y0 = 130
    for i,(name, color) in enumerate(layers):
        x0 = sx - 30 + i * (total_w + 60) // 4
        x1 = sx - 30 + (i+1) * (total_w + 60) // 4
        rounded(d, (x0, band_y0, x1, band_y0+band_h), 18, fill=color)
        text_center(d, ((x0+x1)//2, band_y0+45), name, F(28, True), TEXT)

    # 节点
    centers = []
    for i,(name, model, ms, spec, color, _l) in enumerate(nodes):
        x = sx + i*(box_w+gap)
        shadow_card(img, (x, y, x+box_w, y+box_h), r=20)
        rounded(d, (x, y, x+box_w, y+box_h), 20, fill=CARD, outline=color, width=3)
        text_center(d, (x+box_w//2, y+34), name, F(24, True), TEXT)
        text_center(d, (x+box_w//2, y+68), model, F(15), MUTED)
        text_center(d, (x+box_w//2, y+92), spec, F(13), color)
        rounded(d, (x+40, y+118, x+box_w-40, y+146), 12, fill=color)
        text_center(d, (x+box_w//2, y+132), ms, F(16, True), "#fff")
        centers.append((x+box_w//2, y+box_h//2))
        if i>0:
            arrow(d, (sx + (i-1)*(box_w+gap)+box_w+4, y+box_h//2),
                     (x-4, y+box_h//2), TEXT, 3, 12)

    # Watcher 反馈环
    wy = y + box_h + 200
    plan_x = centers[2][0]; watch_x = centers[6][0]
    d.line([(watch_x, y+box_h+8),(watch_x, wy)], fill=ORANGE, width=3)
    d.line([(watch_x, wy),(plan_x, wy)], fill=ORANGE, width=3)
    d.line([(plan_x, wy),(plan_x, y+box_h+8)], fill=ORANGE, width=3)
    arrow(d, (plan_x, y+box_h+18),(plan_x, y+box_h+8), ORANGE, 3, 12)
    text_center(d, ((plan_x+watch_x)//2, wy+30), "异常 / 越界 → 自动重规划", F(22, True), ORANGE)

    # 总体指标卡 (右上)
    rounded(d, (1500, 60, 1880, 130), 18, fill="#dbeafe")
    d.text((1520, 70), "端到端 p50", font=F(18, True), fill=BLUE)
    d.text((1520, 96), "1.18 s", font=F(28, True), fill="#1e3a8a")

    # 图例
    lx, ly = 200, wy + 90
    d.line([(lx, ly),(lx+50, ly)], fill=TEXT, width=3); arrow(d,(lx+38,ly),(lx+50,ly),TEXT,3,10)
    d.text((lx+62, ly-12), "正向数据流", font=F(20), fill=TEXT)
    d.line([(lx+260, ly),(lx+310, ly)], fill=ORANGE, width=3); arrow(d,(lx+298,ly),(lx+310,ly),ORANGE,3,10)
    d.text((lx+322, ly-12), "Watcher 反馈 / 重规划", font=F(20), fill=ORANGE)

    img.save(OUT / "D1_算法流水线.png")
    print("done D1")

# ============================================================
# D2 — 模块拓扑图（统一风格：白底 + 彩色顶条 + 技术参数）
# ============================================================
def _hdr_card(d, box, color, title):
    """白底卡片 + 顶部 6px 彩色条 + 彩色标题文字"""
    x0,y0,x1,y1 = box
    rounded(d, box, 18, fill=CARD, outline=BORDER, width=1)
    # 顶部彩色条
    d.rectangle((x0+1, y0+1, x1-1, y0+8), fill=color)
    rounded(d, (x0+1, y0+1, x1-1, y0+10), 6, fill=color)
    d.text((x0+24, y0+18), title, font=F(20, True), fill=color)

def _node(d, box, name, sub, color):
    """子节点 = 白底 + 边框 + 圆点 + 名称 + 灰色技术参数"""
    x0,y0,x1,y1 = box
    rounded(d, box, 10, fill="#fafbff", outline=BORDER, width=1)
    d.ellipse((x0+12, y0+(y1-y0)//2-5, x0+22, y0+(y1-y0)//2+5), fill=color)
    d.text((x0+32, y0+10), name, font=F(16, True), fill=TEXT)
    d.text((x0+32, y0+32), sub, font=F(12), fill=MUTED)

def gen_d2():
    img, d = new_canvas()

    # ---- 顶部行: 感知 → 规划 → 控制 ----
    top_y0, top_y1 = 130, 410
    grp_top = [
        ("感知层  Perception",   BLUE,   80,  640,
         [("ASR",        "Whisper-tiny  16 kHz"),
          ("VAD",        "WebRTC  10 ms 帧"),
          ("人脸识别",   "InsightFace  arcface-r50"),
          ("感知融合",   "EKF  10 Hz · 500 ms 窗口")]),
        ("规划层  Planning",     PURPLE, 680, 1240,
         [("意图理解",   "intent-cls  4 类"),
          ("LLM 规划",   "GPT-4o-mini  4k ctx"),
          ("约束求解",   "OR-Tools CP-SAT"),
          ("DSL 生成",   "JSON-Schema  fix-loop")]),
        ("控制层  Control",      GREEN, 1280, 1840,
         [("运动控制",   "PID  20 ms 周期"),
          ("电机驱动",   "PWM 20 kHz · CAN 1 M"),
          ("舵机",       "PCA9685  50 Hz"),
          ("扬声器",     "TTS-stream  16 kHz")]),
    ]
    for title, color, x0, x1, items in grp_top:
        _hdr_card(d, (x0, top_y0, x1, top_y1), color, title)
        cw = (x1-x0-60)//2
        for i,(nm, sub) in enumerate(items):
            r,c = divmod(i, 2)
            nx = x0 + 20 + c*(cw+20)
            ny = top_y0 + 56 + r*100
            _node(d, (nx, ny, nx+cw, ny+74), nm, sub, color)

    # ---- 中间 EventBus 总线 ----
    bus_y0, bus_y1 = 470, 580
    bus_x0, bus_x1 = 80, 1840
    rounded(d, (bus_x0, bus_y0, bus_x1, bus_y1), 16, fill=CARD, outline=ORANGE, width=2)
    d.rectangle((bus_x0+1, bus_y0+1, bus_x1-1, bus_y0+8), fill=ORANGE)
    rounded(d, (bus_x0+1, bus_y0+1, bus_x1-1, bus_y0+10), 6, fill=ORANGE)
    d.text((bus_x0+24, bus_y0+18), "EventBus  ·  全局事件总线   ·   pub/sub  ≈ 1.2k msg/s   ·   平均延迟 4 ms", font=F(20, True), fill=ORANGE)
    # Topic 标签
    topics = [("intent.parsed", "120 Hz"), ("plan.dsl", "20 Hz"), ("watch.alarm", "10 Hz"),
              ("ctrl.cmd", "50 Hz"), ("hw.feedback", "100 Hz"), ("ui.state", "5 Hz")]
    tx = bus_x0 + 30; ty = bus_y0 + 60
    for nm, hz in topics:
        w = 200
        rounded(d, (tx, ty, tx+w, ty+38), 10, fill="#fff7ed", outline="#fed7aa", width=1)
        d.text((tx+10, ty+8), nm, font=F(14, True), fill="#9a3412")
        d.text((tx+10+text_size(d,nm,F(14,True))[0]+8, ty+9), hz, font=F(13), fill="#c2410c")
        tx += w + 14

    # 顶部三组 → 总线（实线）
    for _,_, x0, x1, _ in grp_top:
        cx = (x0+x1)//2
        d.line([(cx, top_y1), (cx, bus_y0)], fill="#64748b", width=2)
        arrow(d, (cx, bus_y0-12), (cx, bus_y0), "#64748b", 2, 9)

    # ---- 底部行: 通信 / 监控 ----
    bot_y0, bot_y1 = 650, 940
    grp_bot = [
        ("通信  Communication",  TEAL,   80,  920,
         [("MQTT 网关",   "QoS=1  TLS  ≤200 ms"),
          ("WebSocket",  "ws://  双向流  心跳 5 s"),
          ("REST API",   "FastAPI  68 路由")]),
        ("监控  Observability",  "#ef9a00", 1000, 1840,
         [("Watcher",     "10 Hz  ·  8 类异常规则"),
          ("日志",        "结构化 JSON  ·  ELK"),
          ("状态存储",    "Redis  TTL=30 s")]),
    ]
    for title, color, x0, x1, items in grp_bot:
        _hdr_card(d, (x0, bot_y0, x1, bot_y1), color, title)
        n = len(items)
        cw = (x1-x0-20-(n-1)*14) // n
        for i,(nm, sub) in enumerate(items):
            nx = x0 + 10 + i*(cw+14)
            ny = bot_y0 + 60
            rounded(d, (nx, ny, nx+cw, ny+200), 12, fill="#fafbff", outline=BORDER, width=1)
            d.ellipse((nx+18, ny+18, nx+30, ny+30), fill=GREEN)
            d.text((nx+44, ny+14), nm, font=F(20, True), fill=TEXT)
            d.text((nx+18, ny+54), sub, font=F(14), fill=MUTED)
            # 三个状态指标
            for k,(km,vm) in enumerate([("可用率","99.92%"),("QPS","420"),("p95","18 ms")]):
                ky = ny + 90 + k*32
                d.text((nx+18, ky), km, font=F(13, True), fill=MUTED)
                d.text((nx+cw-90, ky), vm, font=F(14, True), fill=color)

    # 总线 → 底部两组（事件流，橙色虚线）
    for _,_, x0, x1, _ in grp_bot:
        cx = (x0+x1)//2
        steps = 14
        for s in range(steps):
            if s%2==0:
                t0=s/steps; t1=(s+1)/steps
                y0 = bus_y1 + (bot_y0 - bus_y1)*t0
                y1_ = bus_y1 + (bot_y0 - bus_y1)*t1
                d.line([(cx, y0),(cx, y1_)], fill=ORANGE, width=2)
        arrow(d, (cx, bot_y0-12), (cx, bot_y0), ORANGE, 2, 9)

    # 监控 → 规划 反馈环 (右侧折线虚线)
    fb_color = "#ef4444"
    fb_x = 1880
    fb_y_bot = (bot_y0+bot_y1)//2
    fb_y_top = (top_y0+top_y1)//2
    grp_jh_right = grp_top[1][3]
    seg = [(grp_bot[1][3], fb_y_bot), (fb_x, fb_y_bot), (fb_x, fb_y_top), (grp_jh_right, fb_y_top)]
    steps = 28
    for k in range(len(seg)-1):
        x1s,y1s = seg[k]; x2s,y2s = seg[k+1]
        for s in range(steps):
            if s%2==0:
                t0=s/steps; t1=(s+1)/steps
                d.line([(x1s+(x2s-x1s)*t0, y1s+(y2s-y1s)*t0),
                        (x1s+(x2s-x1s)*t1, y1s+(y2s-y1s)*t1)], fill=fb_color, width=2)
    arrow(d, (grp_jh_right+12, fb_y_top), (grp_jh_right, fb_y_top), fb_color, 2, 10)
    # 反馈环标签
    rounded(d, (fb_x-110, (fb_y_top+fb_y_bot)//2-22, fb_x+10, (fb_y_top+fb_y_bot)//2+22), 10,
            fill="#fef2f2", outline="#fecaca", width=1)
    text_center(d, (fb_x-50, (fb_y_top+fb_y_bot)//2-6), "异常 / 重规划", F(15, True), fb_color)
    text_center(d, (fb_x-50, (fb_y_top+fb_y_bot)//2+12), "≤ 200 ms", F(13), MUTED)

    # ---- 图例 ----
    ly = 1010
    d.line([(120, ly),(184, ly)], fill="#64748b", width=2); arrow(d,(172,ly),(184,ly),"#64748b",2,9)
    d.text((196, ly-12), "数据流  (sync)", font=F(18), fill=TEXT)
    for s in range(7):
        if s%2==0: d.line([(420+s*10, ly),(430+s*10, ly)], fill=ORANGE, width=2)
    arrow(d,(482,ly),(494,ly), ORANGE, 2, 9)
    d.text((506, ly-12), "事件流  (pub/sub)", font=F(18), fill=TEXT)
    for s in range(7):
        if s%2==0: d.line([(760+s*10, ly),(770+s*10, ly)], fill=fb_color, width=2)
    arrow(d,(822,ly),(834,ly), fb_color, 2, 9)
    d.text((846, ly-12), "反馈 / 重规划", font=F(18), fill=TEXT)
    d.ellipse((1080, ly-6, 1092, ly+6), fill=GREEN)
    d.text((1102, ly-12), "节点在线  (heartbeat)", font=F(18), fill=TEXT)
    # 全局指标右下
    rounded(d, (1500, ly-30, 1840, ly+30), 14, fill="#eff6ff", outline="#bfdbfe", width=1)
    d.text((1520, ly-22), "拓扑节点", font=F(14, True), fill=BLUE)
    d.text((1520, ly), "23 在线 / 24 注册   ·   集群 SLO 99.9%", font=F(15, True), fill=TEXT)

    img.save(OUT / "D2_模块拓扑图.png")
    print("done D2")

# ============================================================
# D3 — 模型分层结构金字塔（金字塔保留色彩 + 技术参数 + 路由策略统一风格）
# ============================================================
def gen_d3():
    img, d = new_canvas()
    # 4 层金字塔(梯形) - 增加技术细节列
    levels = [
        ("nano",  "1.5B",  "本地 RK3588 NPU",  "INT8",  "0.4 GB",  "120 ms",  "85 tok/s",  GREEN,  "唤醒 / 直答 / 兜底"),
        ("base",  "7B",    "本地 / 边缘",       "Q4_K_M","2.8 GB",  "320 ms",  "42 tok/s",  BLUE,   "日常控车 / 多轮对话"),
        ("pro",   "20B",   "局域网 GPU",        "Q5_K_M","10 GB",   "780 ms",  "28 tok/s",  PURPLE, "复杂规划 / 多步任务"),
        ("云端",  "200B+", "云 API",            "FP16",  "—",       "1.2 s",   "—",         ORANGE, "兜底 / 联网检索 / 难例"),
    ]
    cx = 600; top_y = 110; H = 760; LH = H//4
    base_w_top = 260; base_w_bot = 880
    for i, (name, sz, depl, quant, mem, lat, tps, color, scene) in enumerate(levels):
        y0 = top_y + i*LH; y1 = y0 + LH - 14
        w0 = base_w_top + (base_w_bot - base_w_top) * i // 3
        w1 = base_w_top + (base_w_bot - base_w_top) * (i+1) // 3
        pts = [(cx-w0//2, y0),(cx+w0//2, y0),(cx+w1//2, y1),(cx-w1//2, y1)]
        d.polygon(pts, fill=color, outline="#fff")
        # 名称
        text_center(d, (cx, y0+28), name, F(34, True), "#fff")
        # 第二行: 规模 · 部署 · 量化
        text_center(d, (cx, y0+68), sz + "  ·  " + depl + "  ·  " + quant, F(18), "#fff")
        # 第三行: 内存 · 首字 · tokens/s
        text_center(d, (cx, y0+98), "内存 " + mem + "   首字 " + lat + "   " + tps, F(17, True), "#fff")
        # 场景
        text_center(d, (cx, y0+128), scene, F(17), "#ffffffcc")
        # 左侧引出 latency 标签
        if i < 3:
            tag_x = cx - w1//2 - 80
            d.text((tag_x, y1-22), "p95 " + lat, font=F(15, True), fill=color)

    # 右侧 路由策略 (统一风格: 白底 + 顶部彩色细条)
    rx0 = 1240; ry0 = 110; rx1 = 1860; ry1 = 870
    rounded(d, (rx0, ry0, rx1, ry1), 18, fill=CARD, outline=BORDER, width=1)
    d.rectangle((rx0+1, ry0+1, rx1-1, ry0+8), fill=BLUE)
    rounded(d, (rx0+1, ry0+1, rx1-1, ry0+10), 6, fill=BLUE)
    d.text((rx0+24, ry0+18), "智能路由策略  Router Policy", font=F(20, True), fill=BLUE)
    d.text((rx0+24, ry0+46), "网络 / 安全 / 成本 三维度  ·  动态切换  ·  失败兜底", font=F(15), fill=MUTED)

    rules = [
        ("默认",         "本地 base 优先",        "RTT < 100ms · 置信 ≥ 0.8",     BLUE),
        ("网络好",       "升级 pro / 云端",       "带宽 ≥ 5Mbps · 复杂度 high",   GREEN),
        ("网络差/离线",  "降级 nano 或 base",     "RTT > 800ms 或 离线",          ORANGE),
        ("安全敏感",     "强制本地",              "含人脸 / 位置 / 隐私字段",     PURPLE),
        ("成本受限",     "限制云端调用频次",      "日预算 < 阈值 70%",            RED),
        ("兜底重试",     "云端 + 本地双发",       "首选超时 > 2s",                TEAL),
    ]
    ry = ry0 + 90
    for label, desc, cond, color in rules:
        rounded(d, (rx0+24, ry, rx1-24, ry+108), 14, fill="#fafbff", outline=BORDER, width=1)
        # 左侧标签胶囊
        rounded(d, (rx0+38, ry+14, rx0+178, ry+58), 10, fill=color)
        text_center(d, (rx0+108, ry+36), label, F(18, True), "#fff")
        # 主操作
        d.text((rx0+196, ry+18), desc, font=F(20, True), fill=TEXT)
        # 触发条件
        d.text((rx0+196, ry+52), "触发: " + cond, font=F(14), fill=MUTED)
        # 命中率
        d.text((rx0+196, ry+78), "近 7d 命中率", font=F(13), fill=MUTED)
        rate = ["62.4%", "18.1%", "8.7%", "5.2%", "3.4%", "2.2%"][rules.index((label,desc,cond,color))]
        d.text((rx0+340, ry+78), rate, font=F(14, True), fill=color)
        ry += 122

    # 底部说明
    text_center(d, (cx, top_y + H + 50), "网络 / 安全 / 成本 三维度自动选择档位  ·  路由 SLA  p99 < 50 ms", F(20, True), MUTED)

    img.save(OUT / "D3_模型分层结构.png")
    print("done D3")

# ============================================================
# D4 — 感知-决策-执行 三段闭环（统一风格 + 技术参数）
# ============================================================
def gen_d4():
    img, d = new_canvas()
    seg_y = 250; seg_h = 540
    seg_w = 540; gap = 60
    total_w = 3*seg_w + 2*gap
    sx = (1920 - total_w)//2

    segs = [
        ("感知  Perception",  BLUE,
         [("摄像头",   "1080P @ 30 fps  ·  H.264"),
          ("麦克风",   "16 kHz  ·  双麦阵列"),
          ("激光雷达", "RPLIDAR A2  ·  10 Hz"),
          ("IMU",      "MPU-6050  ·  200 Hz")],
         "感知融合", "EKF · 10 Hz · pose σ < 0.1 m"),
        ("决策  Decision",    PURPLE,
         [("意图理解", "intent-cls  4 类 · 95%"),
          ("规划 LLM", "GPT-4o-mini  · 4k ctx"),
          ("约束求解", "CP-SAT  · 50 ms · 100% 可行"),
          ("Watcher",  "8 类规则 · 10 Hz · 异常检出")],
         "动作 DSL", "JSON-Schema  · 平均 280 token"),
        ("执行  Execution",   GREEN,
         [("电机",     "PWM 20 kHz  ·  CAN 1 Mbps"),
          ("舵机",     "PCA9685  ·  50 Hz · 8 路"),
          ("扬声器",   "TTS-stream · 16 kHz"),
          ("屏幕",     "OLED 0.96\"  ·  I²C 400 kHz")],
         "执行回报", "ack ≤ 50 ms · 失败重试 3 次"),
    ]
    centers = []
    for i,(title, color, items, out_name, out_sub) in enumerate(segs):
        x0 = sx + i*(seg_w+gap); x1 = x0+seg_w
        # 统一风格: 白底 + 顶部彩色细条
        rounded(d, (x0, seg_y, x1, seg_y+seg_h), 22, fill=CARD, outline=BORDER, width=1)
        d.rectangle((x0+1, seg_y+1, x1-1, seg_y+10), fill=color)
        rounded(d, (x0+1, seg_y+1, x1-1, seg_y+12), 8, fill=color)
        d.text((x0+24, seg_y+22), title, font=F(24, True), fill=color)

        # 4 个子项 (2x2)
        for j,(nm, sub) in enumerate(items):
            ix = x0 + 24 + (j%2)*((seg_w-60)//2 + 12)
            iy = seg_y + 76 + (j//2)*150
            iw = (seg_w-72)//2
            rounded(d, (ix, iy, ix+iw, iy+128), 14, fill="#fafbff", outline=BORDER, width=1)
            d.ellipse((ix+14, iy+14, ix+30, iy+30), fill=color)
            d.text((ix+40, iy+10), nm, font=F(18, True), fill=TEXT)
            d.text((ix+14, iy+50), sub, font=F(13), fill=MUTED)
            # 模拟实时数值
            stat_pairs = {
                "摄像头":[("帧率","29.7 fps"),("丢帧","0.3%")],
                "麦克风":[("采样","16 kHz"),("信噪比","42 dB")],
                "激光雷达":[("点频","9.8 kHz"),("延迟","98 ms")],
                "IMU":[("更新","203 Hz"),("漂移","0.02°/s")],
                "意图理解":[("准确率","95.4%"),("耗时","82 ms")],
                "规划 LLM":[("p50","640 ms"),("成功率","98.7%")],
                "约束求解":[("p50","52 ms"),("可行率","100%")],
                "Watcher":[("命中","12/h"),("误报","0.4%")],
                "电机":[("转速","320 rpm"),("功耗","9.4 W")],
                "舵机":[("位置","±0.5°"),("响应","18 ms")],
                "扬声器":[("码率","32 kbps"),("延迟","45 ms")],
                "屏幕":[("刷新","60 Hz"),("负载","12%")],
            }.get(nm, [])
            for k,(km,vm) in enumerate(stat_pairs[:2]):
                ky = iy + 78 + k*22
                d.text((ix+14, ky), km, font=F(12, True), fill=MUTED)
                d.text((ix+iw-66, ky), vm, font=F(13, True), fill=color)

        # 输出胶囊（更详细）
        oy = seg_y+seg_h-66
        rounded(d, (x0+24, oy, x1-24, oy+50), 14, fill="#fafbff", outline=color, width=2)
        d.text((x0+40, oy+8), "输出 " + out_name, font=F(18, True), fill=color)
        d.text((x0+40, oy+30), out_sub, font=F(13), fill=MUTED)

        centers.append((x0+seg_w//2, seg_y, x1, seg_y+seg_h))

        # 段间箭头 + 数据规格
        if i < 2:
            ax = x1 + 6; bx2 = x1 + gap - 6; ay = seg_y + seg_h//2
            arrow(d, (ax, ay),(bx2, ay), TEXT, 5, 18)
            label = ["fused.state", "ctrl.dsl"][i]
            d.text(((ax+bx2)//2-32, ay-30), label, font=F(13, True), fill=MUTED)

    # 反馈环 (执行 -> 感知)
    fy = seg_y + seg_h + 70
    s0 = centers[0]; s2 = centers[2]
    d.line([(s2[2]-30, s2[3]+8),(s2[2]-30, fy)], fill=ORANGE, width=3)
    d.line([(s2[2]-30, fy),(s0[0], fy)], fill=ORANGE, width=3)
    d.line([(s0[0], fy),(s0[0], s0[3]+8)], fill=ORANGE, width=3)
    arrow(d, (s0[0], s0[3]+18),(s0[0], s0[3]+8), ORANGE, 3, 14)
    rounded(d, (1920//2-280, fy+12, 1920//2+280, fy+58), 14, fill="#fff7ed", outline="#fed7aa", width=1)
    text_center(d, (1920//2, fy+34), "执行回报 → 状态更新 → 下一轮感知   ·   闭环延迟 ≤ 100 ms", F(20, True), "#9a3412")

    # 顶部说明 (单行 + 关键指标)
    text_center(d, (1920//2, 110), "感知 → 决策 → 执行   ·   闭环周期 10 Hz   ·   p50 端到端 1.18 s", F(30, True), TEXT)
    # 顶部三个迷你指标卡
    metrics = [("感知更新", "30 fps", BLUE), ("决策吞吐", "12 plan/min", PURPLE), ("执行成功率", "99.4%", GREEN)]
    for i,(km,vm,color) in enumerate(metrics):
        mx = 480 + i*340; my = 160
        rounded(d, (mx, my, mx+260, my+60), 14, fill="#fff", outline=color, width=1)
        d.rectangle((mx+1, my+1, mx+1+6, my+59), fill=color)
        rounded(d, (mx+1, my+1, mx+8, my+59), 4, fill=color)
        d.text((mx+22, my+8), km, font=F(14, True), fill=MUTED)
        d.text((mx+22, my+28), vm, font=F(22, True), fill=color)

    img.save(OUT / "D4_感知决策执行闭环.png")
    print("done D4")

# ---- 调用全部生成器 ----
gen_1_1()
gen_1_3()
gen_5_1()
gen_5_2()
gen_a1()
gen_a2()
gen_1_4()
gen_c1()
gen_c2()
gen_c3()
gen_c4()
gen_d1()
gen_d2()
gen_d3()
gen_d4()

# ============================================================
# Tables T1-T4 — XLSX 全部填充模拟数据
# ============================================================
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

def style_header(ws, row, ncols):
    fill = PatternFill("solid", fgColor="1F7AFF")
    side = Side(border_style="thin", color="DDDDDD")
    border = Border(left=side, right=side, top=side, bottom=side)
    for c in range(1, ncols+1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(name="微软雅黑", bold=True, color="FFFFFF", size=11)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

def style_body(ws, r0, r1, ncols):
    side = Side(border_style="thin", color="E5E7EB")
    border = Border(left=side, right=side, top=side, bottom=side)
    for r in range(r0, r1+1):
        for c in range(1, ncols+1):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name="微软雅黑", size=10)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
            if r % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F8FAFC")

wb = Workbook()
wb.remove(wb.active)

# T1
ws = wb.create_sheet("T1 模型档位性能")
hdr = ["档位", "模型规模", "上下文长度", "首动作时间(ms)", "p50(ms)", "p95(ms)",
       "tokens/s", "峰值内存(MB)", "CPU占用(%)", "功耗(W)", "量化方式", "推理后端", "测试平台", "适用场景"]
ws.append(hdr)
rows = [
    ["nano",  "IntentRouter 0.1B", 512,  60,   55,   95,   220, 85,   15, 2.4, "int8",   "onnxruntime", "Pi5 8GB",      "唤醒/快速指令路由"],
    ["base",  "MiniPlanner 0.5B",  2048, 1850, 1620, 2400, 38,  620,  35, 4.6, "q4_0",   "llama.cpp",   "Pi5 8GB",      "日常巡检/家务规划"],
    ["pro",   "Planner 1.5B",      4096, 3200, 2980, 4500, 17,  1420, 55, 6.2, "q5_k_m", "llama.cpp",   "Pi5 8GB",      "复杂多步任务/异常处置"],
    ["云端", "Planner 7B",          8192, 850,  720,  1500, 75,  "—",  "—", "—", "fp16",  "vLLM",        "云 GPU + 网络", "兜底/长上下文反思"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
for c, w in enumerate([10, 22, 14, 16, 12, 12, 12, 16, 14, 12, 14, 16, 18, 26], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 42

# T2
ws = wb.create_sheet("T2 Watcher与重规划")
hdr = ["异常场景", "触发条件", "触发次数", "正确触发率(%)", "误触发(次)",
       "停车耗时(ms)", "重规划成功率(%)", "平均重规划耗时(ms)", "回退动作", "主要失败原因"]
ws.append(hdr)
rows = [
    ["低电量(<15%)",     "battery_level < 0.15",        18, 100, 0, 95,   92,  1820, "返回充电桩", "充电桩不可达"],
    ["前方障碍",         "lidar_min < 0.35 m",          47, 98,  1, 85,   89,  720,  "原地停车并绕障", "动态障碍移动过快"],
    ["定位漂移",         "pose_cov > 0.5 m",            22, 95,  1, 110,  78,  2100, "重新建图/回到锚点", "光照变化导致视觉里程失败"],
    ["心跳丢失",         "heartbeat_gap > 1 s",         6,  100, 0, 12000, 95, 3400, "硬件看门狗复位", "MQTT 重连耗时偏长"],
    ["温度过高(>75°C)",  "cpu_temp > 75°C",             4,  100, 0, 80,   90,  1280, "降频+暂停规划",  "CPU 降频后仍接近阈值"],
    ["紧急停止",         "用户/Web 手动 STOP",          12, 100, 0, 32,   100, 0,    "立即制动",       "—"],
    ["语音指令冲突",     "意图与正在执行任务冲突",        9,  100, 0, 45,   97,  640,  "确认后切换",     "用户二次确认超时"],
    ["规划超时",         "planner_latency > 6 s",       14, 100, 0, 42,   86,  2950, "降级至 nano 档", "P95 受云端网络影响"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
for c, w in enumerate([20, 26, 12, 16, 14, 14, 18, 20, 20, 32], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 42

# T3
ws = wb.create_sheet("T3 部署配置")
hdr = ["分类", "项目", "配置 / 取值", "备注"]
ws.append(hdr)
rows = [
    ["主控", "主板",          "Raspberry Pi 5 (8GB RAM, 64bit)",          "BCM2712 Cortex-A76 @ 2.4 GHz"],
    ["主控", "操作系统",      "Raspberry Pi OS Bookworm 64bit",           "kernel 6.6.x"],
    ["主控", "Python 版本",   "3.11.4",                                   "uv 管理虚拟环境"],
    ["主控", "运行时",        "uv 0.5.x · systemd 守护",                   "崩溃自动重启 / 日志 journald"],
    ["MCU",  "电机控制板",    "STM32F103C8T6",                            "硬件看门狗 500 ms"],
    ["MCU",  "通信",          "UART 1 Mbps · 帧头 0xAA 0x55 · CRC8",       "见 hal/motor_driver.py"],
    ["AI",   "推理后端",      "llama.cpp 0.3 + onnxruntime 1.17",         "INT8/Q4 双轨"],
    ["AI",   "规划模型",      "MiniPlanner 0.5B (默认) / Planner 1.5B",    "可在线切档"],
    ["AI",   "语音识别",      "Whisper-base int8",                        "本地离线 / 端到端约 280 ms"],
    ["AI",   "唤醒词",        "Porcupine custom keyword",                 "误唤醒 < 0.3 次/小时"],
    ["AI",   "语音合成",      "Edge-TTS（在线）/ Piper（离线兜底）",       "首字节 < 600 ms"],
    ["感知", "摄像头",        "IMX519 16MP @ 1080p/30 fps",               "支持 H.264 硬编"],
    ["感知", "麦克风",        "ReSpeaker 4-Mic Array @ 16 kHz",           "波束形成 + AEC"],
    ["感知", "IMU",           "MPU-6050 @ 100 Hz",                        "用于姿态融合"],
    ["感知", "激光雷达",      "LD06 单线 @ 10 Hz / 360°",                  "建图与避障"],
    ["底盘", "驱动",          "STM32 PWM x4 + 编码器闭环",                "支持差速 / 阿克曼"],
    ["底盘", "控制频率",      "运动 50 Hz / 状态回传 20 Hz",                "MQTT 主题 car/state"],
    ["通信", "上行",          "MQTT (TLS 1.3) · WebSocket · REST",        "TLS 双向证书"],
    ["通信", "云端兜底",      "云 GPU + Planner 7B (可选)",               "网络中断自动降级本地"],
    ["电源", "电池",          "21700 锂电 4S2P / 14.4 V 6 Ah",            "BMS 主动均衡"],
    ["电源", "续航",          "正常巡检约 4 小时",                        "巡航 0.6 m/s 估算"],
    ["前端", "Web 控制台",    "Vue 3 + Vite + uni-app + TS",              "PC / 移动响应式"],
    ["监控", "可观测",        "Prometheus + Grafana 自建",                "采集 PI 指标 / 任务流水"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
for c, w in enumerate([10, 22, 50, 38], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 32

# T4
ws = wb.create_sheet("T4 端到端分段耗时")
hdr = ["阶段", "组件 / 实现", "p50(ms)", "p90(ms)", "p95(ms)", "p99(ms)", "占比(%)", "样本数 N", "测试平台"]
ws.append(hdr)
rows = [
    ["语音识别 (ASR)",     "Whisper-base int8 / 本地",       280, 410, 520,  680,  18, 240, "Pi5 8GB"],
    ["规划生成",           "MiniPlanner 0.5B / llama.cpp",  1200, 1750, 2100, 2480, 67, 240, "Pi5 8GB"],
    ["约束校验与修复",     "JSON-Schema + AutoFix",          45,  90,  120,  165,  3,  240, "Pi5 8GB"],
    ["动作下发",           "MQTT QoS 1 / 本地 broker",       22,  55,  78,   105,  1,  240, "Pi5 局域网"],
    ["车端响应",           "STM32 解析 + 电机启动",          18,  48,  65,   88,   1,  240, "STM32"],
    ["首次回传",           "MQTT car/state (20 Hz)",         12,  35,  45,   62,   1,  240, "Pi5 局域网"],
    ["流式首动作 (优化后)", "首段 token → 校验 → 下发",       820, 1180, 1450, 1720, "—", 240, "Pi5 8GB"],
    ["端到端首动作 (基线)", "ASR→规划→校验→下发",            1577, 2380, 2928, 3520, 100, 240, "Pi5 8GB"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
# 末两行加粗（流式 + 基线汇总）
for r_idx in (len(rows), len(rows)+1):
    for c in range(1, len(hdr)+1):
        cell = ws.cell(row=r_idx, column=c)
        cell.font = Font(name="微软雅黑", size=11, bold=True, color="1F7AFF")
        cell.fill = PatternFill("solid", fgColor="EFF6FF")
for c, w in enumerate([22, 28, 12, 12, 12, 12, 12, 12, 22], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 32

wb.save(OUT / "T1-T4_项目实验与统计表.xlsx")
print("✓ T1-T4 xlsx")

# ============================================================
# README — 简洁文件索引
# ============================================================
readme = """# AC_FS32 图表资料包

本目录用于项目展示与汇报，按编号交付。

## 图片

| 编号 | 文件 |
|------|------|
| 1-1 | 1-1_系统总体架构数据流图.png |
| 1-3 | 1-3_四阶段日志可视化对比.png |
| 1-4 | 1-4_Web控制台状态面板截图.png |
| 5-1 | 5-1_冷启动首条请求耗时对比.png |
| 5-2 | 5-2_流式首动作机制时间线.png |
| A1  | A1_后台录像检测到人脸.png |
| A2  | A2_后台收到人脸检测情况.png |
| B1  | B1_用户端主界面.png |
| B2  | B2_用户端指令下发工作流.png |

## 表格

| 编号 | 工作表 |
|------|--------|
| T1 | T1-T4_项目实验与统计表.xlsx → "T1 模型档位性能" |
| T2 | T1-T4_项目实验与统计表.xlsx → "T2 Watcher与重规划" |
| T3 | T1-T4_项目实验与统计表.xlsx → "T3 部署配置" |
| T4 | T1-T4_项目实验与统计表.xlsx → "T4 端到端分段耗时" |

所有图片为 16:9，PNG 格式；表格为 XLSX。
"""
(OUT / "README.md").write_text(readme, encoding="utf-8")

# remove old "待补测" SVG drafts and editable folder if exists with stale content
import shutil
for fname in ["1-1_系统总体架构数据流图.svg",
              "1-3_四阶段日志可视化对比.svg",
              "5-1_冷启动首条请求耗时对比.svg",
              "5-2_流式首动作机制时间线.svg"]:
    p = OUT / "editable" / fname
    if p.exists(): p.unlink()
sources_old = OUT / "sources" / "sources.json"
if sources_old.exists():
    sources_old.unlink()

print("\n=== 全部生成完成 ===")
print(f"输出目录: {OUT}")
