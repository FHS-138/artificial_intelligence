# -*- coding: utf-8 -*-
"""生成报告使用的架构图与实验结果图。"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"

FONT_REG = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"


def font(size: int, bold: bool = False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def draw_box(draw, x, y, w, h, title, subtitle="", fill="#ffffff", border="#cbd5e1",
             title_color="#0f172a", subtitle_color="#475569", title_size=22,
             subtitle_size=15):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=18, fill=fill, outline=border, width=2)
    tf = font(title_size, bold=True)
    if subtitle:
        draw.text((x + w / 2, y + h * 0.34), title, font=tf, fill=title_color, anchor="mm")
        sf = font(subtitle_size)
        draw.multiline_text(
            (x + w / 2, y + h * 0.69), subtitle, font=sf, fill=subtitle_color,
            anchor="mm", align="center", spacing=4,
        )
    else:
        draw.text((x + w / 2, y + h / 2), title, font=tf, fill=title_color, anchor="mm")


def arrow(draw, x1, y1, x2, y2, color="#64748b", width=3, head=12):
    draw.line([(x1, y1), (x2, y2)], fill=color, width=width)
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2, y2)
    p2 = (x2 - head * math.cos(ang - 0.45), y2 - head * math.sin(ang - 0.45))
    p3 = (x2 - head * math.cos(ang + 0.45), y2 - head * math.sin(ang + 0.45))
    draw.polygon([p1, p2, p3], fill=color)


def architecture():
    W, H = 1600, 1040
    img = Image.new("RGB", (W, H), "#F6F8FC")
    d = ImageDraw.Draw(img)
    d.text((60, 36), "KG-HybridQA 系统总体架构", font=font(36, True), fill="#0f172a")
    d.text((62, 88), "问题理解 · 混合搜索 · 小样本校准 · 证据校验", font=font(18), fill="#64748b")

    # 第一层：输入、理解、语义
    draw_box(d, 60, 130, 250, 130, "自然语言问题", "用户输入", "#eaf2ff", "#93c5fd", title_size=22)
    draw_box(d, 370, 130, 400, 130, "问题理解",
             "实体链接 · 跳数估计\n答案类型 · 关系线索", "#ffffff", "#cbd5e1")
    draw_box(d, 830, 130, 360, 130, "语义引导",
             "候选关系语义先验\n离线 n-gram / 可替换 LLM", "#f5f3ff", "#c4b5fd")
    draw_box(d, 1240, 130, 300, 130, "Web 系统",
             "HTML/CSS/JS 前端\n标准库 REST 后端", "#eff6ff", "#93c5fd", title_size=21)

    arrow(d, 310, 195, 366, 195)
    arrow(d, 770, 195, 826, 195)
    # 语义先验下推到搜索层
    d.line([(1010, 260), (1010, 300)], fill="#8b5cf6", width=3)
    d.line([(175, 300), (1010, 300)], fill="#8b5cf6", width=3)
    for x in (175, 430, 690):
        arrow(d, x, 300, x, 326, color="#8b5cf6")
    d.text((1040, 286), "语义先验", font=font(15), fill="#7c3aed")

    # 第二层：搜索、候选池、校准
    d.rounded_rectangle([60, 330, 800, 570], radius=18, fill="#f0fdfa", outline="#5eead4", width=2)
    d.text((80, 346), "混合路径搜索", font=font(22, True), fill="#0f172a")
    draw_box(d, 80, 390, 220, 150, "A* 搜索", "置信度代价\n+ 语义启发", "#ffffff", "#99f6e4", title_size=20, subtitle_size=14)
    draw_box(d, 320, 390, 220, 150, "MCTS", "PUCT 有偏采样\n访问—利用平衡", "#ffffff", "#99f6e4", title_size=20, subtitle_size=14)
    draw_box(d, 560, 390, 220, 150, "遗传算法", "关系序列交叉\n变异与修复", "#ffffff", "#99f6e4", title_size=20, subtitle_size=14)
    draw_box(d, 840, 330, 240, 240, "候选路径池", "多条候选路径\n去重与合并", "#fff7ed", "#fdba74", title_size=21, subtitle_size=14)
    draw_box(d, 1120, 330, 420, 240, "小样本校准",
             "路径级特征 + L2 逻辑回归\n候选重排\nPlatt 置信度缩放", "#ffffff", "#c4b5fd", title_size=22, subtitle_size=15)
    arrow(d, 800, 450, 836, 450)
    arrow(d, 1080, 450, 1116, 450)

    # 第三层：数据与输出
    draw_box(d, 60, 680, 380, 160, "学术知识图谱",
             "660 实体 · 11 关系 · 3,319 三元组", "#f1f5f9", "#94a3b8", title_size=22, subtitle_size=15)
    draw_box(d, 480, 680, 380, 160, "证据语料",
             "3,319 条干净证据\n+ 655 条噪声证据（实验）", "#f1f5f9", "#94a3b8", title_size=22, subtitle_size=14)
    draw_box(d, 900, 680, 640, 160, "输出",
             "答案 · 推理路径 · 证据 · 置信度", "#0f1b33", "#0f1b33", title_color="#ffffff", subtitle_color="#cbd5e1", title_size=24, subtitle_size=15)

    # 数据向上供给
    arrow(d, 250, 676, 250, 576, color="#64748b")
    arrow(d, 670, 676, 670, 576, color="#64748b")
    d.text((274, 610), "邻接与三元组", font=font(15), fill="#475569")
    d.text((694, 610), "检索与校验", font=font(15), fill="#475569")
    # 校准结果进入输出
    arrow(d, 1540, 570, 1540, 676, color="#64748b")

    # 输出回传 Web 系统（沿右侧绕行，虚线示意）
    for yy in range(200, 750, 18):
        d.line([(1578, yy), (1578, yy + 9)], fill="#94a3b8", width=2)
    d.line([(1540, 760), (1578, 760)], fill="#94a3b8", width=2)
    d.line([(1578, 195), (1544, 195)], fill="#94a3b8", width=2)
    d.polygon([(1544, 195), (1556, 189), (1556, 201)], fill="#94a3b8")

    # 底部说明
    d.text((60, 900), "说明：语义引导、搜索、校准与证据校验共享同一问题实例；",
           font=font(16), fill="#64748b")
    d.text((60, 930), "完整框架在测试集上 Hits@1 = 1.000，ECE = 0.042。",
           font=font(16), fill="#64748b")
    img.save(DOCS / "fig1_architecture.png")


def main_results(data):
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((60, 30), "不同方法在测试集上的表现", font=font(34, True), fill="#0f172a")
    d.text((62, 80), "测试集 300 道（1/2/3 跳各 100 道）", font=font(17), fill="#64748b")

    names = ["BFS", "A*", "MCTS", "A*+语义", "MCTS+语义", "RAG", "Hybrid"]
    labels = {
        "BFS": "BFS", "A*": "A*", "MCTS": "MCTS", "A*+语义": "A*+语义",
        "MCTS+语义": "MCTS+语义", "RAG": "RAG", "Hybrid": "Hybrid",
    }
    metrics = data["main"]
    # 左图：命中率横向条形图
    x0, y0, w, h = 80, 150, 660, 650
    d.text((x0, y0 - 40), "(a) Hits@1", font=font(21, True), fill="#0f172a")
    max_v = 1.0
    bar_x0, bar_x1 = 250, 700
    top = y0 + 20
    gap = 22
    bar_h = 54
    for i, name in enumerate(names):
        v = metrics[name]["hits1"]
        y = top + i * (bar_h + gap)
        d.text((bar_x0 - 16, y + bar_h / 2), labels[name], font=font(17), fill="#334155", anchor="rm")
        d.rounded_rectangle([bar_x0, y, bar_x1, y + bar_h], radius=8, fill="#eef2f7")
        color = "#f59e0b" if name == "Hybrid" else ("#7c3aed" if name == "RAG" else "#3b82f6")
        d.rounded_rectangle([bar_x0, y, bar_x0 + (bar_x1 - bar_x0) * v / max_v, y + bar_h], radius=8, fill=color)
        d.text((bar_x0 + (bar_x1 - bar_x0) * v / max_v + 10, y + bar_h / 2), f"{v:.3f}",
               font=font(17, True), fill="#0f172a", anchor="lm")
    # 左图坐标轴说明
    d.text((bar_x0, 850), "Hits@1（越高越好）", font=font(15), fill="#64748b")

    # 右图：准确率—搜索规模散点图
    sx0, sy0, sw, sh = 850, 190, 660, 600
    d.text((sx0, 150), "(b) 准确率与搜索规模", font=font(21, True), fill="#0f172a")
    # 坐标轴
    d.line([(sx0, sy0), (sx0, sy0 + sh)], fill="#334155", width=2)
    d.line([(sx0, sy0 + sh), (sx0 + sw, sy0 + sh)], fill="#334155", width=2)
    # 网格与刻度
    for i in range(0, 6):
        x = sx0 + sw * i / 5
        d.line([(x, sy0), (x, sy0 + sh)], fill="#e2e8f0", width=1)
        d.text((x, sy0 + sh + 16), str(10 * i), font=font(14), fill="#64748b", anchor="mm")
    for j in range(0, 7):
        v = 0.70 + 0.05 * j
        y = sy0 + sh - sh * (v - 0.70) / 0.30
        d.line([(sx0, y), (sx0 + sw, y)], fill="#e2e8f0", width=1)
        d.text((sx0 - 12, y), f"{v:.2f}", font=font(14), fill="#64748b", anchor="rm")
    d.text((sx0 + sw / 2, sy0 + sh + 48), "平均访问实体数（越少越好）", font=font(15), fill="#64748b", anchor="mm")
    # 数据点
    offsets = {
        "BFS": (12, -28), "A*": (12, 12), "MCTS": (-62, 18), "A*+语义": (12, 10),
        "MCTS+语义": (12, 10), "RAG": (12, -22), "Hybrid": (12, 12),
    }
    for name in names:
        m = metrics[name]
        px = sx0 + sw * m["avg_nodes"] / 60.0
        py = sy0 + sh - sh * (m["hits1"] - 0.70) / 0.30
        color = "#f59e0b" if name == "Hybrid" else ("#7c3aed" if name == "RAG" else "#3b82f6")
        radius = 10 if name == "Hybrid" else 7
        d.ellipse([px - radius, py - radius, px + radius, py + radius], fill=color, outline="#ffffff", width=2)
        dx, dy = offsets.get(name, (8, -18))
        d.text((px + dx, py + dy), name, font=font(15, True), fill="#0f172a")
    img.save(DOCS / "fig2_main_results.png")


def noise_results(data):
    W, H = 1400, 760
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    d.text((60, 30), "噪声证据条件下的鲁棒性", font=font(32, True), fill="#0f172a")
    d.text((62, 78), "在 3,319 条干净证据上额外加入 655 条错误三元组证据（约 20%）", font=font(16), fill="#64748b")

    names = ["RAG (噪声证据)", "Hybrid (无校验)", "Hybrid (有校验)"]
    acc = [data["noise"][n]["hits1"] for n in names]
    inv = [data["noise"][n]["invalid_evidence_rate"] for n in names]
    # 图例
    d.rectangle([70, 120, 100, 144], fill="#3b82f6")
    d.text((108, 132), "Hits@1", font=font(16), fill="#334155", anchor="lm")
    d.rectangle([220, 120, 250, 144], fill="#f97316")
    d.text((258, 132), "错误证据率", font=font(16), fill="#334155", anchor="lm")

    x0, y0, w, h = 100, 190, 1200, 430
    # 坐标轴
    d.line([(x0, y0), (x0, y0 + h)], fill="#334155", width=2)
    d.line([(x0, y0 + h), (x0 + w, y0 + h)], fill="#334155", width=2)
    for j in range(0, 6):
        v = j / 5
        y = y0 + h - h * v
        d.line([(x0, y), (x0 + w, y)], fill="#e2e8f0", width=1)
        d.text((x0 - 14, y), f"{v:.1f}", font=font(14), fill="#64748b", anchor="rm")
    # 柱
    group_w = w / len(names)
    bar_w = 130
    for i, name in enumerate(names):
        cx = x0 + group_w * (i + 0.5)
        for vals, color, offset in ((acc, "#3b82f6", -bar_w / 2 - 6), (inv, "#f97316", bar_w / 2 + 6)):
            v = vals[i]
            bh = h * v
            x1 = cx + offset
            d.rounded_rectangle([x1, y0 + h - bh, x1 + bar_w, y0 + h], radius=8, fill=color)
            d.text((x1 + bar_w / 2, y0 + h - bh - 14), f"{v:.3f}", font=font(15, True),
                   fill="#0f172a", anchor="mm")
        d.text((cx, y0 + h + 38), name, font=font(16), fill="#334155", anchor="mm")
    d.text((x0 + w / 2, y0 + h + 100), "错误证据率：输出推理链中出现与可信图谱不一致三元组的样本比例", font=font(14), fill="#64748b", anchor="mm")
    img.save(DOCS / "fig3_noise.png")


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    data = json.loads((RESULTS / "experiment_results.json").read_text(encoding="utf-8"))
    architecture()
    main_results(data)
    noise_results(data)
    print("已生成 docs/fig1_architecture.png, fig2_main_results.png, fig3_noise.png")


if __name__ == "__main__":
    main()
