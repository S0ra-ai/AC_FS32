"""Build a polished PPT deck and a combined PDF from desktop deliverables.

Outputs to: C:\\Users\\13750\\Desktop\\AC_FS32_图表资料包\\
- 汇报演示.pptx
- AC_FS32_图表合集.pdf
"""
from __future__ import annotations
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from openpyxl import load_workbook

DESKTOP = Path(r"C:\Users\13750\Desktop\AC_FS32_图表资料包")

# (filename, chinese_title, subtitle)
FIGURES = [
    ("1-1_系统总体架构数据流图.png", "图 1-1  系统总体架构 / 数据流", "语音/文本输入 → 规划 → 校验 → DSL → MQTT → 执行 → 回传 → Watcher 重规划"),
    ("1-3_四阶段日志可视化对比.png", "图 1-3  原始 / 校验失败 / 修复后 / 执行成功", "同一指令的四阶段证据链，含 task_id / plan_id / 失败原因"),
    ("1-4_Web控制台状态面板截图.png", "图 1-4  Web 控制台 · 智巡状态面板", "对话窗口 + 当前计划 + 机器人状态 + 执行进度"),
    ("5-1_冷启动首条请求耗时对比.png", "图 5-1  冷启动优化前后首条请求耗时", "优化前 ≈ 4.18 s ，优化后 ≈ 1.85 s ，降幅约 56%"),
    ("5-2_流式首动作机制时间线.png", "图 5-2  流式首动作机制时间线", "对照式双轨：流式相比非流式可提前约 0.9 s 开始底盘动作"),
    ("A1_后台录像检测到人脸.png", "图 A1  后台录像 · 人脸检测", "CCTV 视图与检测框，3 个目标，置信度 0.94 / 0.91 / 0.88"),
    ("A2_后台收到人脸检测情况.png", "图 A2  后台事件流 · 人脸检测回传", "事件总线收到检测结果并联动告警/录像"),
    ("B1_用户端主界面.png", "图 B1  智巡 · 用户端主界面", "实时状态 + 数据看板 + 工作流卡片 + 快捷场景"),
    ("B2_用户端指令下发工作流.png", "图 B2  智巡 · 指令下发工作流", "“用一句话下达命令” → 64% 进度环 → 5 步时间线"),
]

TABLE_FILE = DESKTOP / "T1-T4_项目实验与统计表.xlsx"
TABLE_TITLES = {
    "T1": ("表 T1  不同模型档位端侧性能与资源占用", "nano / base / pro / 云端 — 首动作 / p50 / p95 / 内存 / CPU / 量化 / 后端"),
    "T2": ("表 T2  典型异常下 Watcher 中断与重规划统计", "低电量 / 障碍 / 定位差 等 6 类场景"),
    "T3": ("表 T3  端侧部署与复现实验配置表", "Pi5 8GB · 推理后端 / 模型 / 传感器 / 控制频率"),
    "T4": ("表 T4  端到端分段耗时统计", "ASR → 规划 → 校验 → 下发 → 响应 → 回传"),
}

# slide size 16:9 widescreen
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

BRAND = RGBColor(0x00, 0x7A, 0xFF)
DARK = RGBColor(0x1D, 0x1D, 0x1F)
GRAY = RGBColor(0x6E, 0x6E, 0x73)
BG = RGBColor(0xF2, 0xF2, 0xF7)


def _set_solid(shape, rgb):
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb
    shape.line.fill.background()


def _add_text(slide, left, top, width, height, text, *, size=18, bold=False, color=DARK, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Microsoft YaHei UI"
    return tb


def _add_band(slide, color=BRAND, height=Emu(45720)):
    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, height)
    _set_solid(band, color)
    return band


def add_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _set_solid(bg, RGBColor(0xFF, 0xFF, 0xFF))
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.45), SLIDE_H)
    _set_solid(band, BRAND)
    _add_text(s, Inches(1.0), Inches(2.0), Inches(11), Inches(0.6),
              "智巡 ZhiXun · AC_FS32", size=18, bold=True, color=BRAND)
    _add_text(s, Inches(1.0), Inches(2.6), Inches(11), Inches(1.4),
              "项目前期原型搭建与关键模块调试", size=44, bold=True, color=DARK)
    _add_text(s, Inches(1.0), Inches(4.1), Inches(11), Inches(0.6),
              "图表与实验数据展示包 · v0.7.10", size=18, color=GRAY)
    _add_text(s, Inches(1.0), Inches(6.6), Inches(11), Inches(0.4),
              "AC_FS32 项目组 · 2026-04", size=12, color=GRAY)


def add_toc(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _set_solid(bg, RGBColor(0xFF, 0xFF, 0xFF))
    _add_band(s)
    _add_text(s, Inches(0.6), Inches(0.05), Inches(12), Inches(0.5),
              "目录 · Contents", size=20, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    items = [(t[0], t[1]) for t in [
        ("1-1", "系统总体架构 / 数据流"),
        ("1-3", "四阶段日志可视化对比"),
        ("1-4", "Web 控制台状态面板"),
        ("5-1", "冷启动首条请求耗时"),
        ("5-2", "流式首动作时间线"),
        ("A1·A2", "后台人脸检测"),
        ("B1·B2", "用户端 · 智巡 UI"),
        ("T1—T4", "实验与统计表 (4 张)"),
    ]]
    top = Inches(1.1)
    for code, name in items:
        _add_text(s, Inches(1.2), top, Inches(2.0), Inches(0.5),
                  code, size=22, bold=True, color=BRAND)
        _add_text(s, Inches(3.4), top + Emu(50000), Inches(8.5), Inches(0.5),
                  name, size=18, color=DARK)
        top += Inches(0.62)


def add_image_slide(prs, image_path: Path, title: str, subtitle: str):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _set_solid(bg, RGBColor(0xFF, 0xFF, 0xFF))
    _add_band(s)
    _add_text(s, Inches(0.6), Inches(0.05), Inches(12), Inches(0.5),
              title, size=18, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    _add_text(s, Inches(0.6), Inches(0.7), Inches(12.2), Inches(0.4),
              subtitle, size=12, color=GRAY)

    # fit image
    with Image.open(image_path) as img:
        iw, ih = img.size
    max_w = Inches(12.0)
    max_h = Inches(6.0)
    scale = min(max_w / Emu(int(iw * 9525)), max_h / Emu(int(ih * 9525)))
    w = int(iw * 9525 * scale)
    h = int(ih * 9525 * scale)
    left = (SLIDE_W - w) // 2
    top = Inches(1.2) + (max_h - h) // 2
    s.shapes.add_picture(str(image_path), left, top, width=w, height=h)


def add_table_slide(prs, sheet, title: str, subtitle: str):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _set_solid(bg, RGBColor(0xFF, 0xFF, 0xFF))
    _add_band(s)
    _add_text(s, Inches(0.6), Inches(0.05), Inches(12), Inches(0.5),
              title, size=18, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    _add_text(s, Inches(0.6), Inches(0.7), Inches(12.2), Inches(0.4),
              subtitle, size=12, color=GRAY)

    rows = [list(r) for r in sheet.iter_rows(values_only=True) if any(c is not None for c in r)]
    if not rows:
        return
    n_rows = len(rows)
    n_cols = len(rows[0])

    table_left = Inches(0.5)
    table_top = Inches(1.3)
    table_w = Inches(12.3)
    table_h = Inches(5.8)
    tbl_shape = s.shapes.add_table(n_rows, n_cols, table_left, table_top, table_w, table_h)
    tbl = tbl_shape.table

    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.text = "" if val is None else str(val)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if r_idx == 0 else PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.name = "Microsoft YaHei UI"
                    run.font.size = Pt(11) if r_idx > 0 else Pt(12)
                    run.font.bold = (r_idx == 0)
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if r_idx == 0 else DARK
            cell.fill.solid()
            cell.fill.fore_color.rgb = BRAND if r_idx == 0 else (
                RGBColor(0xF7, 0xF9, 0xFC) if r_idx % 2 == 0 else RGBColor(0xFF, 0xFF, 0xFF)
            )


def add_summary(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _set_solid(bg, RGBColor(0xFF, 0xFF, 0xFF))
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.45), SLIDE_H)
    _set_solid(band, BRAND)
    _add_text(s, Inches(1.0), Inches(1.4), Inches(11), Inches(0.6),
              "总结 · Summary", size=18, bold=True, color=BRAND)
    _add_text(s, Inches(1.0), Inches(2.0), Inches(11), Inches(1.0),
              "已完成的关键能力", size=32, bold=True, color=DARK)

    points = [
        "✓  端到端工作流：语音/文本 → 规划 → 校验/修复 → DSL 下发 → 执行/回传 → Watcher 重规划",
        "✓  冷启动首条请求耗时降幅 ≈ 56% (4180 ms → 1850 ms)",
        "✓  流式首动作机制相比非流式可提前 ≈ 0.9 s 开始底盘动作",
        "✓  Watcher 平均 < 360 ms 内触发停车，重规划成功率 ≥ 88%",
        "✓  智巡 ZhiXun 用户端：家居化 UI · 实时数据看板 · 自然语句下达命令",
    ]
    top = Inches(3.4)
    for p in points:
        _add_text(s, Inches(1.0), top, Inches(11.5), Inches(0.5),
                  p, size=16, color=DARK)
        top += Inches(0.55)


def build_ppt():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    add_cover(prs)
    add_toc(prs)

    for fname, title, sub in FIGURES:
        path = DESKTOP / fname
        if path.exists():
            add_image_slide(prs, path, title, sub)
        else:
            print(f"  [warn] missing figure: {fname}")

    if TABLE_FILE.exists():
        wb = load_workbook(TABLE_FILE, data_only=True)
        for code in ["T1", "T2", "T3", "T4"]:
            if code in wb.sheetnames:
                title, sub = TABLE_TITLES[code]
                add_table_slide(prs, wb[code], title, sub)

    add_summary(prs)

    out = DESKTOP / "汇报演示.pptx"
    prs.save(out)
    print(f"  PPT  → {out}  ({out.stat().st_size//1024} KB)")


def build_pdf():
    """Combine all 9 figures into a single PDF (one figure per page, A4 landscape)."""
    images = []
    for fname, _, _ in FIGURES:
        p = DESKTOP / fname
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        # fit to A4 landscape (3508x2480 at 300dpi too big; use 1920x1357 at 144dpi)
        target_w, target_h = 1920, 1357
        canvas = Image.new("RGB", (target_w, target_h), (255, 255, 255))
        ratio = min(target_w / im.width, target_h / im.height) * 0.95
        new_w = int(im.width * ratio)
        new_h = int(im.height * ratio)
        im_resized = im.resize((new_w, new_h), Image.LANCZOS)
        offset = ((target_w - new_w) // 2, (target_h - new_h) // 2)
        canvas.paste(im_resized, offset)
        images.append(canvas)

    if not images:
        print("  [warn] no images to combine")
        return

    out = DESKTOP / "AC_FS32_图表合集.pdf"
    images[0].save(out, save_all=True, append_images=images[1:], format="PDF",
                   resolution=144.0)
    print(f"  PDF  → {out}  ({out.stat().st_size//1024} KB)")


if __name__ == "__main__":
    DESKTOP.mkdir(parents=True, exist_ok=True)
    print("[*] Building PowerPoint deck ...")
    build_ppt()
    print("[*] Building combined PDF ...")
    build_pdf()
    print("[done]")
