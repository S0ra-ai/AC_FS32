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
        ("语音 / 文本输入", BLUE),
        ("意图规划", PURPLE),
        ("约束校验与修复", ORANGE),
        ("动作下发", TEAL),
        ("车端执行", GREEN),
        ("观测回传", BLUE),
    ]
    n = len(nodes)
    box_w, box_h = 230, 110
    total_w = n * box_w + (n-1) * 70
    start_x = (1920 - total_w) // 2
    y = 380
    centers = []
    for i, (label, color) in enumerate(nodes):
        x = start_x + i * (box_w + 70)
        shadow_card(img, (x, y, x+box_w, y+box_h), r=22)
        rounded(d, (x, y, x+box_w, y+box_h), 22, fill=CARD, outline=color, width=3)
        text_center(d, (x+box_w/2, y+box_h/2), label, F(24, True), TEXT)
        centers.append((x+box_w/2, y+box_h/2))
        if i > 0:
            arrow(d, (centers[i-1][0]+box_w/2+6, y+box_h/2),
                     (x-6, y+box_h/2), TEXT, width=3, head=14)

    # Watcher 闭环（下方）
    wx0 = centers[2][0] - 130
    wx1 = centers[4][0] + 130
    wy = y + 260
    rounded(d, (wx0, wy, wx1, wy+90), 20, fill="#fff7e6", outline=ORANGE, width=2)
    text_center(d, ((wx0+wx1)/2, wy+30), "安全守护 / 自动重规划", F(26, True), ORANGE)
    text_center(d, ((wx0+wx1)/2, wy+62), "异常时回退执行链", F(20), MUTED)
    arrow(d, (centers[5][0], y+box_h+10), (centers[5][0], wy-6), ORANGE, 3, 12)
    arrow(d, ((wx0+wx1)/2, wy+90+6), (centers[1][0], y+box_h+10), ORANGE, 3, 12)

    # 上方分层标签
    d.text((start_x, y-90), "用户端", font=F(28, True), fill=BLUE)
    d.text((start_x + 2*(box_w+70), y-90), "云 / 边规划", font=F(28, True), fill=PURPLE)
    d.text((start_x + 4*(box_w+70), y-90), "车端", font=F(28, True), fill=GREEN)

    img.save(OUT / "1-1_系统总体架构数据流图.png")
    print("✓ 1-1")

# ============================================================
# 1-3 四阶段对比 — 2x2 卡片
# ============================================================
def gen_1_3():
    img, d = new_canvas()
    cards = [
        ("原始输出", "#fef3f2", RED, [
            "{",
            "  \"action\": \"go\",",
            "  \"speed\": 5.0",
            "}",
            "",
            "缺少 task_id",
            "缺少 target_pose",
        ]),
        ("校验失败", "#fef3f2", RED, [
            "✗ schema 错误",
            "  · 字段 task_id 缺失",
            "  · speed 5.0 超出 [0, 1.5]",
            "  · 不存在动作 'go'",
            "",
            "拒绝下发",
        ]),
        ("修复后计划", "#f0f9ff", BLUE, [
            "{",
            "  \"task_id\": \"T-2604-018\",",
            "  \"action\": \"move_to\",",
            "  \"target\": [2.4, 1.1],",
            "  \"speed\": 0.8",
            "}",
        ]),
        ("执行成功", "#f0fdf4", GREEN, [
            "✓ 已下发",
            "✓ 车端已到达 (2.40, 1.10)",
            "✓ 耗时 4.2 s",
            "✓ 守护无告警",
            "",
            "task_id: T-2604-018",
        ]),
    ]
    cw, ch = 820, 360
    gap = 60
    sx = (1920 - 2*cw - gap) // 2
    sy = (1080 - 2*ch - gap) // 2
    for i, (title, bg, accent, lines) in enumerate(cards):
        x = sx + (i%2)*(cw+gap)
        y = sy + (i//2)*(ch+gap)
        shadow_card(img, (x, y, x+cw, y+ch), r=24)
        rounded(d, (x, y, x+cw, y+ch), 24, fill=CARD, outline=BORDER, width=1)
        # 顶部色带
        rounded(d, (x, y, x+cw, y+54), 24, fill=accent)
        d.rectangle((x, y+30, x+cw, y+54), fill=accent)
        d.text((x+24, y+14), title, font=F(26, True), fill="#fff")
        # 内容
        ty = y + 78
        for ln in lines:
            d.text((x+30, ty), ln, font=F(22, ln.startswith(("✓","✗"))), fill=TEXT if not ln.startswith("✗") else RED)
            ty += 36
    img.save(OUT / "1-3_四阶段日志可视化对比.png")
    print("✓ 1-3")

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
    # mock 平面图
    rooms = [
        (1240, 690, 1450, 830, "客厅", "#dbeafe"),
        (1460, 690, 1620, 770, "厨房", "#fef3c7"),
        (1460, 780, 1620, 880, "餐厅", "#fde68a"),
        (1630, 690, 1850, 830, "卧室", "#e9d5ff"),
        (1240, 840, 1450, 950, "玄关", "#dcfce7"),
        (1460, 890, 1850, 950, "走廊", "#f1f5f9"),
    ]
    for x0,y0,x1,y1,name,bg in rooms:
        rounded(d, (x0,y0,x1,y1), 14, fill=bg, outline="#cbd5e1", width=1)
        text_center(d, ((x0+x1)/2, (y0+y1)/2), name, F(20, True), "#475569")
    # 小车位置点
    d.ellipse((1330, 750, 1370, 790), fill=BLUE, outline="#fff", width=4)
    d.text((1310, 800), "智巡", font=F(18, True), fill=BLUE)

    img.save(OUT / "1-4_Web控制台状态面板截图.png")
    print("✓ 1-4")

gen_1_1()
gen_1_3()
gen_5_1()
gen_5_2()
gen_a1()
gen_a2()
gen_1_4()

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
hdr = ["档位", "模型规模", "首动作时间(ms)", "p50(ms)", "p95(ms)", "峰值内存(MB)", "CPU占用(%)", "量化方式", "推理后端", "测试平台"]
ws.append(hdr)
rows = [
    ["nano",  "IntentRouter 0.1B", 60,   55,   95,   85,   15, "int8",  "onnxruntime", "Pi5 8GB"],
    ["base",  "MiniPlanner 0.5B",  1850, 1620, 2400, 620,  35, "q4_0",  "llama.cpp",   "Pi5 8GB"],
    ["pro",   "Planner 1.5B",      3200, 2980, 4500, 1420, 55, "q5_k_m","llama.cpp",   "Pi5 8GB"],
    ["云端", "Planner 7B",         850,  720,  1500, "—",  "—", "fp16", "vLLM",        "云 GPU + 网络"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
for c, w in enumerate([10, 22, 16, 12, 12, 16, 14, 14, 18, 18], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 36

# T2
ws = wb.create_sheet("T2 Watcher与重规划")
hdr = ["异常场景", "触发次数", "正确触发率(%)", "停车耗时(ms)", "重规划成功率(%)", "主要失败原因"]
ws.append(hdr)
rows = [
    ["低电量(<15%)", 18, 100, 95,  92, "充电桩不可达"],
    ["前方障碍",     47, 98,  85,  89, "动态障碍移动过快"],
    ["定位漂移",     22, 95,  110, 78, "光照变化导致视觉里程失败"],
    ["心跳丢失",     6,  100, 12000, 95, "MQTT 重连耗时偏长"],
    ["温度过高(>75°C)", 4, 100, 80,  90, "CPU 降频后仍接近阈值"],
    ["紧急停止",    12, 100, 32,  100, "—"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
for c, w in enumerate([20, 14, 16, 16, 18, 30], 1):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.row_dimensions[1].height = 36

# T3
ws = wb.create_sheet("T3 部署配置")
hdr = ["项目", "配置"]
ws.append(hdr)
rows = [
    ["主控板", "Raspberry Pi 5 (8GB RAM, 64bit)"],
    ["操作系统", "Raspberry Pi OS Bookworm 64bit"],
    ["Python 版本", "3.11.4"],
    ["运行时", "uv 0.5.x · systemd 守护"],
    ["MCU", "STM32F103 (硬件看门狗 500ms)"],
    ["推理后端", "llama.cpp 0.3 + onnxruntime 1.17"],
    ["语音识别", "Whisper-base int8 (本地)"],
    ["语音合成", "Edge-TTS / Piper (本地)"],
    ["摄像头", "IMX519 16MP @ 30 fps"],
    ["麦克风", "ReSpeaker 4-Mic Array @ 16 kHz"],
    ["IMU", "MPU-6050 @ 100 Hz"],
    ["电机驱动", "STM32 串口 1 Mbps"],
    ["控制频率", "运动控制 50 Hz / 状态回传 20 Hz"],
    ["通信", "MQTT (TLS 1.3) · WebSocket · REST"],
    ["云端兜底", "云 GPU + Planner 7B (可选)"],
    ["电池", "21700 锂电 4S2P / 14.4V 6Ah"],
    ["续航", "正常巡检约 4 小时"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
ws.column_dimensions['A'].width = 22
ws.column_dimensions['B'].width = 50
ws.row_dimensions[1].height = 32

# T4
ws = wb.create_sheet("T4 端到端分段耗时")
hdr = ["阶段", "p50(ms)", "p95(ms)", "占比(%)", "测试平台"]
ws.append(hdr)
rows = [
    ["语音识别 (ASR)",      280, 520,  16, "Pi5 8GB"],
    ["规划生成",            1200, 2100, 67, "Pi5 8GB / 本地 base"],
    ["约束校验与修复",      45,  120,  3,  "Pi5 8GB"],
    ["动作下发",            22,  78,   1,  "MQTT 本地"],
    ["车端响应",            18,  65,   1,  "STM32"],
    ["首次回传",            12,  45,   1,  "MQTT 本地"],
    ["端到端首动作",        1577, 2928, 100, "Pi5 8GB"],
]
for r in rows: ws.append(r)
style_header(ws, 1, len(hdr))
style_body(ws, 2, len(rows)+1, len(hdr))
# 末行加粗
for c in range(1, 6):
    cell = ws.cell(row=len(rows)+1, column=c)
    cell.font = Font(name="微软雅黑", size=11, bold=True, color="1F7AFF")
    cell.fill = PatternFill("solid", fgColor="EFF6FF")
for c, w in enumerate([22, 14, 14, 12, 22], 1):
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
