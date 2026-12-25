# -*- coding: utf-8 -*-
"""生成课程论文 DOCX。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"
OUT = ROOT.parent / "202425310604_冯焕珊_知识图谱多跳推理混合路径搜索.docx"

RES = json.loads((RESULTS / "experiment_results.json").read_text(encoding="utf-8"))
DS = RES["dataset"]
M = RES["main"]
A = RES["ablation"]
N = RES["noise"]
EX = RES["examples"]

BLACK = RGBColor(0, 0, 0)
GRAY = RGBColor(0x59, 0x59, 0x59)


def set_run_font(run, ascii_font="Times New Roman", east="宋体", size=10.5,
                 bold=False, italic=False, color=None):
    run.font.name = ascii_font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), east)


def set_style_font(style, ascii_font="Times New Roman", east="宋体", size=10.5, bold=False):
    style.font.name = ascii_font
    style.font.size = Pt(size)
    style.font.bold = bold
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), east)


def setup_styles(doc):
    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, size=10.5)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)

    def add(name, base="Normal"):
        st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = styles[base]
        return st

    body = add("BodyText")
    set_style_font(body, size=10.5)
    body.paragraph_format.line_spacing = 1.5
    body.paragraph_format.first_line_indent = Pt(21)
    body.paragraph_format.space_after = Pt(3)
    body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    body2 = add("BodyNoIndent")
    set_style_font(body2, size=10.5)
    body2.paragraph_format.line_spacing = 1.5
    body2.paragraph_format.first_line_indent = Pt(0)
    body2.paragraph_format.space_after = Pt(3)
    body2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    body3 = add("BodyList")
    set_style_font(body3, size=10.5)
    body3.paragraph_format.line_spacing = 1.5
    body3.paragraph_format.left_indent = Cm(0.74)
    body3.paragraph_format.first_line_indent = Pt(0)
    body3.paragraph_format.space_after = Pt(2)
    body3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    abstract = add("AbstractText")
    set_style_font(abstract, size=9.5)
    abstract.paragraph_format.line_spacing = 1.3
    abstract.paragraph_format.first_line_indent = Pt(19)
    abstract.paragraph_format.space_after = Pt(2)
    abstract.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    kw = add("KeywordsText")
    set_style_font(kw, size=9.5)
    kw.paragraph_format.line_spacing = 1.4
    kw.paragraph_format.space_after = Pt(8)

    for name, size in (("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 11)):
        st = styles[name]
        set_style_font(st, east="黑体", size=size, bold=True)
        st.font.color.rgb = BLACK
        st.paragraph_format.first_line_indent = Pt(0)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.25
        st.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 9)
        st.paragraph_format.space_after = Pt(6 if name == "Heading 1" else 4)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    caption = add("CaptionText")
    set_style_font(caption, size=9)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.first_line_indent = Pt(0)
    caption.paragraph_format.line_spacing = 1.15
    caption.paragraph_format.space_before = Pt(3)
    caption.paragraph_format.space_after = Pt(5)

    formula = add("FormulaText")
    set_style_font(formula, ascii_font="Cambria Math", size=10.5)
    formula.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    formula.paragraph_format.first_line_indent = Pt(0)
    formula.paragraph_format.line_spacing = 1.3
    formula.paragraph_format.space_before = Pt(3)
    formula.paragraph_format.space_after = Pt(3)

    ref = add("ReferenceText")
    set_style_font(ref, size=9.5)
    ref.paragraph_format.left_indent = Cm(0.74)
    ref.paragraph_format.first_line_indent = Cm(-0.74)
    ref.paragraph_format.line_spacing = 1.2
    ref.paragraph_format.space_after = Pt(2)
    ref.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    code = add("CodeText")
    set_style_font(code, ascii_font="Consolas", size=8.5)
    code.paragraph_format.line_spacing = 1.05
    code.paragraph_format.first_line_indent = Pt(0)
    code.paragraph_format.space_after = Pt(0)

    cover_title = add("CoverTitle")
    set_style_font(cover_title, east="宋体", size=24, bold=True)
    cover_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover_title.paragraph_format.space_after = Pt(18)

    cover_main = add("CoverMainTitle")
    set_style_font(cover_main, east="黑体", size=21, bold=True)
    cover_main.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover_main.paragraph_format.line_spacing = 1.3
    cover_main.paragraph_format.space_after = Pt(0)

    cover_sub = add("CoverSubtitle")
    set_style_font(cover_sub, east="黑体", size=15, bold=False)
    cover_sub.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover_sub.paragraph_format.space_before = Pt(10)
    cover_sub.paragraph_format.space_after = Pt(10)

    cover_info = add("CoverInfo")
    set_style_font(cover_info, east="宋体", size=14, bold=True)
    cover_info.paragraph_format.line_spacing = 1.6
    cover_info.paragraph_format.space_after = Pt(2)

    paper_title = add("PaperTitle")
    set_style_font(paper_title, east="黑体", size=18, bold=True)
    paper_title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paper_title.paragraph_format.line_spacing = 1.25
    paper_title.paragraph_format.space_after = Pt(4)

    paper_sub = add("PaperSubtitle")
    set_style_font(paper_sub, east="宋体", size=11)
    paper_sub.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paper_sub.paragraph_format.space_after = Pt(8)

    author = add("AuthorLine")
    set_style_font(author, east="宋体", size=10.5)
    author.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author.paragraph_format.space_after = Pt(2)

    affiliation = add("AffiliationLine")
    set_style_font(affiliation, east="宋体", size=9)
    affiliation.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    affiliation.paragraph_format.space_after = Pt(10)

    return styles


def add_para(doc, text, style="BodyText"):
    p = doc.add_paragraph(style=style)
    run = p.add_run(text)
    set_run_font(run, size=doc.styles[style].font.size.pt if doc.styles[style].font.size else 10.5)
    return p


def add_lead_para(doc, lead, rest, style="BodyList"):
    p = doc.add_paragraph(style=style)
    r1 = p.add_run(lead)
    set_run_font(r1, size=10.5, bold=True)
    r2 = p.add_run(rest)
    set_run_font(r2, size=10.5)
    return p


def add_formula(doc, parts):
    p = doc.add_paragraph(style="FormulaText")
    for text, mode in parts:
        r = p.add_run(text)
        set_run_font(r, ascii_font="Cambria Math", size=10.5)
        if mode == "sub":
            r.font.subscript = True
        elif mode == "sup":
            r.font.superscript = True
    return p


def set_cell_shading(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def remove_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        borders.append(element)
    tblPr.append(borders)


def set_table_borders(table, color="B4BCC8", sz=4):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(sz))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)
        borders.append(element)
    tblPr.append(borders)


def set_col_widths(table, widths_cm):
    for row in table.rows:
        for idx, width in enumerate(widths_cm):
            row.cells[idx].width = Cm(width)


def add_table(doc, caption, headers, rows, widths_cm, align=None, font_size=8.5):
    if caption:
        p = doc.add_paragraph(style="CaptionText")
        p.add_run(caption)
        p.paragraph_format.keep_with_next = True
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    hdr = table.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for i, h in enumerate(headers):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(h))
        set_run_font(r, size=font_size, bold=True)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "EAF2FF")
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            if align and i < len(align):
                p.alignment = align[i]
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val))
            set_run_font(r, size=font_size)
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_col_widths(table, widths_cm)
    # 尽量避免表格跨页拆行：行内不允许拆分，并让前面的行与下一行保持在一起
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        cantSplit = OxmlElement("w:cantSplit")
        cantSplit.set(qn("w:val"), "true")
        trPr.append(cantSplit)
    for row in table.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    doc.add_paragraph(style="BodyNoIndent")
    return table


def add_figure(doc, path, caption, width_cm=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    if caption:
        cp = doc.add_paragraph(style="CaptionText")
        cp.add_run(caption)
        cp.paragraph_format.keep_with_next = False


def add_code_block(doc, lines, caption=None):
    if caption:
        p = doc.add_paragraph(style="CaptionText")
        p.add_run(caption)
        p.paragraph_format.keep_with_next = True
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, color="D5DCE6", sz=4)
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F7F9FC")
    cell.text = ""
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.style = "CodeText"
        r = p.add_run(line if line else " ")
        set_run_font(r, ascii_font="Consolas", east="宋体", size=8.5)
    cell.width = Cm(15.5)
    doc.add_paragraph(style="BodyNoIndent")


def add_page_number_footer(section):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("第 ")
    set_run_font(r1, size=9, color=GRAY)
    run = p.add_run()
    set_run_font(run, size=9, color=GRAY)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(text)
    run._r.append(fld_end)
    r2 = p.add_run(" 页")
    set_run_font(r2, size=9, color=GRAY)


def set_page_number_start(section, start=1):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        cols = sectPr.find(qn("w:cols"))
        if cols is not None:
            cols.addprevious(pgNumType)
        else:
            sectPr.append(pgNumType)
    pgNumType.set(qn("w:start"), str(start))


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.6)
    section.right_margin = Cm(2.6)
    section.header.is_linked_to_previous = False
    setup_styles(doc)
    doc.core_properties.title = "从训练走向落地：面向知识图谱多跳推理的混合路径搜索框架与幻觉抑制研究"
    doc.core_properties.author = "冯焕珊"
    doc.core_properties.subject = "《人工智能》期末课程论文"

    # ---------------- 封面 ----------------
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph(style="CoverTitle")
    r = p.add_run("《人工智能》期末课程论文")
    set_run_font(r, east="宋体", size=24, bold=True)

    p = doc.add_paragraph(style="CoverMainTitle")
    r = p.add_run("从训练走向落地：")
    set_run_font(r, east="黑体", size=21, bold=True)
    p = doc.add_paragraph(style="CoverMainTitle")
    r = p.add_run("面向知识图谱多跳推理的")
    set_run_font(r, east="黑体", size=20, bold=True)
    p = doc.add_paragraph(style="CoverMainTitle")
    r = p.add_run("混合路径搜索框架与幻觉抑制研究")
    set_run_font(r, east="黑体", size=20, bold=True)
    p = doc.add_paragraph(style="CoverSubtitle")
    r = p.add_run("——KG-HybridQA 系统的设计与实现")
    set_run_font(r, east="黑体", size=15)

    for _ in range(4):
        doc.add_paragraph()

    info = [
        ("学    院", "数学与信息学院（软件学院）"),
        ("专    业", "计算机科学与技术"),
        ("姓    名", "冯焕珊"),
        ("学    号", "202425310604"),
        ("指导教师", "王美华  副教授"),
        ("GitHub 网址", "https://github.com/（提交前填写）"),
        ("拟投期刊", "无"),
        ("提交日期", "2026 年 12 月 24 日"),
    ]
    table = doc.add_table(rows=len(info), cols=2)
    table.style = doc.styles["Normal Table"]
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    remove_table_borders(table)
    for i, (k, v) in enumerate(info):
        c0, c1 = table.rows[i].cells
        c0.width = Cm(4.2)
        c1.width = Cm(11.2)
        c0.text = ""
        c1.text = ""
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r0 = p0.add_run(k + "：")
        set_run_font(r0, east="宋体", size=14, bold=True)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r1 = p1.add_run(v)
        set_run_font(r1, east="宋体", size=14, bold=True)
    for row in table.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # ---------------- 正文 ----------------
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    body.top_margin = Cm(2.54)
    body.bottom_margin = Cm(2.54)
    body.left_margin = Cm(2.6)
    body.right_margin = Cm(2.6)
    set_page_number_start(body, 1)
    add_page_number_footer(body)

    p = doc.add_paragraph(style="PaperTitle")
    r = p.add_run("从训练走向落地：")
    set_run_font(r, east="黑体", size=18, bold=True)
    p = doc.add_paragraph(style="PaperTitle")
    r = p.add_run("面向知识图谱多跳推理的")
    set_run_font(r, east="黑体", size=18, bold=True)
    p = doc.add_paragraph(style="PaperTitle")
    r = p.add_run("混合路径搜索框架与幻觉抑制研究")
    set_run_font(r, east="黑体", size=18, bold=True)
    p = doc.add_paragraph(style="PaperSubtitle")
    r = p.add_run("——KG-HybridQA 系统的设计与实现")
    set_run_font(r, east="宋体", size=11)

    p = doc.add_paragraph(style="AuthorLine")
    r = p.add_run("冯焕珊")
    set_run_font(r, size=10.5)
    r = p.add_run("    指导教师：王美华  副教授")
    set_run_font(r, size=10.5)
    p = doc.add_paragraph(style="AffiliationLine")
    r = p.add_run("（数学与信息学院（软件学院），计算机科学与技术，202425310604）")
    set_run_font(r, size=9)

    # 摘要
    p = doc.add_paragraph(style="BodyNoIndent")
    r = p.add_run("摘  要")
    set_run_font(r, east="黑体", size=10.5, bold=True)
    p.paragraph_format.space_before = Pt(6)
    abstract = (
        "大语言模型在知识密集型问答中表现出较强的语义泛化能力，但其推理过程缺乏结构化约束，"
        "容易在知识图谱多跳问答中出现跳步、编造关系等幻觉。本文以知识图谱多跳推理为任务载体，"
        "设计并实现了一个名为 KG-HybridQA 的课程项目系统。系统把问题理解、A* 与 MCTS 路径搜索、"
        "遗传算法精炼、小样本路径校准和对比式证据校验组织在同一推理闭环中：A* 与 MCTS 负责生成候选路径，"
        "遗传算法在关系序列层面重组候选，逻辑回归校准器对路径特征进行重排并给出置信度，"
        "证据校验模块检查检索语料与图谱三元组的一致性。为便于复现，本文构建了包含 660 个实体、"
        "11 种关系和 3,319 条三元组的合成学术知识图谱，以及 450 道 1—3 跳问题。在 300 道测试问题上，"
        f"完整框架的 Hits@1 为 {M['Hybrid']['hits1']:.3f}，路径 F1 为 {M['Hybrid']['path_f1']:.3f}，"
        f"ECE 为 {M['Hybrid']['ece']:.3f}；去掉小样本校准后 Hits@1 降至 {A['w/o calibration']['hits1']:.3f}，"
        f"去掉语义引导后降至 {A['w/o semantic']['hits1']:.3f}。噪声证据实验中，"
        f"RAG 基线的错误证据采纳率为 {N['RAG (噪声证据)']['invalid_evidence_rate']:.3f}；"
        f"完整框架引入证据校验后，错误证据率降至 {N['Hybrid (有校验)']['invalid_evidence_rate']:.3f}。"
        "实验同时表明，语义引导在单独 A* 上提升明显，但在完整框架中边际收益较小；"
        "遗传算法在本合成数据上没有带来可测的准确率提升。本文还讨论了系统实现、评测口径与局限，"
        "为后续接入公开数据集和真实大模型提供了可复用的代码基础。"
    )
    add_para(doc, abstract, "AbstractText")
    p = doc.add_paragraph(style="KeywordsText")
    r = p.add_run("关键词：")
    set_run_font(r, size=9.5, bold=True)
    r = p.add_run("知识图谱；多跳推理；A*搜索；蒙特卡洛树搜索；遗传算法；检索增强生成；幻觉抑制；小样本校准")
    set_run_font(r, size=9.5)

    # 一、背景与目标
    doc.add_heading("一、背景与目标", level=1)
    doc.add_heading("1.1 研究背景", level=2)
    add_para(doc,
        "过去十年，人工智能在图像识别、语音识别、机器翻译和对话生成等预设任务上取得了显著进展，"
        "但这些进展大多建立在数据分布相对封闭、任务边界相对清晰的实验设定之上。当智能系统进入真实业务场景时，"
        "数据往往带有噪声和缺失，问题表述更加开放，评价标准也不再是单一的准确率，这也带来了安全、鲁棒性与可靠性问题[25]。"
        "知识密集型推理是观察这一差距的一个合适切口："
        "系统既要从自然语言问题中理解用户意图，又要在结构化知识中定位相关事实，还要把多条事实组合成可验证的推理链。"
        "大语言模型（Large Language Model, LLM）提升了语义理解和生成的灵活性，但其参数化知识存在时效性差、"
        "长尾覆盖不足和“幻觉”（Hallucination）等问题[5-7]；知识图谱（Knowledge Graph, KG）以三元组形式提供显式、"
        "可追溯的知识，但覆盖范围有限、构建成本高，且对自然语言问题的语义泛化能力较弱[1-4,22]。"
        "如何把两者结合起来，是当前知识图谱问答研究的一个重要方向[14-15,26]。")
    add_para(doc,
        "知识图谱以（头实体，关系，尾实体）三元组刻画实体及其关联。多跳推理（Multi-hop Reasoning）要求系统从问题中的"
        "主题实体出发，沿着多条关系边寻找答案，例如“某位研究人员的导师所在机构位于哪座城市”需要依次使用“导师”“就职于”"
        "“位于”三种关系。与单跳问答相比，多跳推理的搜索空间随跳数增长迅速，候选关系之间的语义差异也更细微。"
        "WebQSP 和 ComplexWebQuestions（CWQ）是该任务常用的两个基准数据集[1-2]：前者主要围绕问题实体附近的子图进行推理，"
        "后者包含更复杂的组合问句。早期方法多采用语义解析或查询图生成[1-2]，随后出现了知识图谱与文本的早期融合[3]、"
        "迭代检索[4]、知识表示学习[8-9,22]和图神经网络[10]等路线；近期工作开始把知识图谱与大语言模型结合[14-15]。")
    add_para(doc,
        "从系统落地的角度看，多跳推理面临三个具体困难。第一，搜索空间爆炸。真实图谱中实体度数高、关系类型多，"
        "朴素广度优先搜索（Breadth-First Search, BFS）或深度优先搜索（Depth-First Search, DFS）在 3 跳以上会迅速耗尽预算。"
        "第二，语义鸿沟。A* 搜索、蒙特卡洛树搜索（Monte Carlo Tree Search, MCTS）等经典搜索依赖人工设计的启发函数或随机模拟，"
        "难以理解自然语言问题与图谱关系之间的细粒度对应；当问题中出现“第一作者”“主研究领域”这类相近关系时，仅靠图结构容易走错。"
        "第三，幻觉与不可靠。大语言模型直接生成答案或推理链时，可能出现跳步、编造关系、把“作者”当成“第一作者”等问题；"
        "检索增强生成（Retrieval-Augmented Generation, RAG）虽然引入了外部知识，但如果检索结果与问题语义不匹配，"
        "反而会把错误证据带入生成过程[5,11-13]。这三个困难分别对应搜索效率、语义引导和输出可靠性，"
        "本文的框架设计也围绕这三条线索展开。")

    doc.add_heading("1.2 问题提出", level=2)
    add_para(doc,
        "本文关注的核心问题是：在候选路径数量随跳数增长、关系语义又存在细粒度差异的条件下，如何用有限的搜索预算找到正确路径，"
        "并对输出给出可校准的置信度与可追溯的证据。已有工作分别从语义解析、图嵌入、图神经网络和检索增强等角度缓解了部分问题，"
        "但在一个课程项目中同时实现“候选生成—排序—置信度—证据”四个环节的系统仍不多见。具体而言，本文需要解决以下问题："
        "（1）如何在不把标准关系序列直接泄露给搜索器的前提下，利用问题语义缩小候选关系范围；（2）如何在 A* 与 MCTS 之间共享候选，"
        "并用遗传算法对关系序列做局部重组；（3）如何在只有少量开发集标注时校准路径打分，使置信度接近实际命中率；"
        "（4）如何识别检索证据与知识图谱冲突的情况，并在生成阶段回退到符号路径。")
    add_para(doc,
        "需要说明的是，本文的目标不是提出一个新的端到端模型，而是从课程项目的角度，把已有方法组织成一个可运行、可解释、"
        "可复现的系统，并用实验检验各模块的实际贡献。课程环境没有稳定的大模型接口，因此语义引导模块使用轻量字符 n-gram 语义先验"
        "作为离线替代，但保留与真实大模型一致的接口；实验数据也采用可控的合成图谱。这样的取舍使得本文的结论主要反映混合搜索、"
        "校准与证据校验机制，而不是某个具体大模型或某个公开数据集上的绝对性能；这一点在讨论部分会进一步说明。")

    doc.add_heading("1.3 研究目标与主要工作", level=2)
    add_para(doc,
        "本文的目标可以概括为三点：第一，构建一个包含前端与后端的多跳推理演示系统，用户可以在页面上输入问题、选择推理方法、"
        "查看推理路径和证据；第二，实现 A*、MCTS、遗传算法、小样本校准与对比式证据校验，并用统一的路径数据结构把它们联系起来；"
        "第三，设计可复现的实验，比较不同方法在命中率、路径质量、搜索规模和置信度校准上的差异。围绕这些目标，本文完成了以下工作：")
    add_lead_para(doc, "（1）系统实现：",
        "使用 Python 标准库实现 REST 后端，使用 HTML/CSS/JavaScript 实现单页前端；后端不依赖第三方包，前端不依赖 CDN，"
        "降低了课程环境中的运行门槛。系统提供单方法推理、多方法对比、图谱浏览和随机题目等交互。")
    add_lead_para(doc, "（2）算法整合：",
        "把问题理解、语义引导、A*/MCTS 候选生成、遗传算法精炼、逻辑回归校准和证据校验放在同一条候选路径生命周期中；"
        "所有模块共享一个 Path 数据结构，便于替换和调试。")
    add_lead_para(doc, "（3）实验评估：",
        f"构建 660 个实体、{DS['kg']['n_relations']} 种关系、{DS['kg']['n_triples']:,} 条三元组的合成学术知识图谱和 "
        f"{DS['n_dev'] + DS['n_test']} 道问题，在 {DS['n_test']} 道测试问题上进行对比、消融和噪声证据实验，"
        "并报告实际的 Hits@1、路径 F1、平均访问实体数、ECE 和错误证据率。")
    add_lead_para(doc, "（4）可复现性：",
        "数据生成、实验、绘图和本文档均由脚本生成；仓库提供 requirements、测试用例、演示视频脚本和 README，"
        "读者可以在不安装第三方包的情况下启动 Web 系统。")

    # 二、相关技术与工具准备
    doc.add_heading("二、相关技术与工具准备", level=1)
    doc.add_heading("2.1 知识图谱多跳推理", level=2)
    add_para(doc,
        "知识图谱可以表示为 G=(E,R,T)，其中 E 是实体集合，R 是关系集合，T 是三元组集合。多跳问答给定自然语言问题 q，"
        "要求从主题实体 e0 出发找到一条路径 e0→e1→…→ek，使路径上的关系与问题语义一致，终点 ek 是答案。"
        "根据问题类型的不同，答案可以是实体、机构、城市、研究主题或会议/期刊。多跳推理的难点在于：候选路径数量随跳数指数增长；"
        "同一实体可能有多条出边；问题中的关系表述与图谱关系名不一定完全一致；最终答案还需要满足类型约束。")
    add_para(doc,
        "早期方法以语义解析和查询图生成为主。Yih 等[1]提出分阶段的查询图生成方法，把问题映射为知识图谱上的查询图；"
        "Talmor 和 Berant[2]构建了 ComplexWebQuestions，把复杂问题分解为多跳子问题。Sun 等[3]提出知识图谱与文本的早期融合，"
        "Sun 等[4]则用 PullNet 在知识图谱和文本上做迭代检索。知识表示学习方面，TransE[8]把关系视为实体嵌入之间的平移，"
        "RotatE[9]把关系视为复空间中的旋转；这些方法提高了链接预测的泛化能力，但路径的可解释性较弱。图神经网络方面，"
        "GCN[10]通过邻居聚合学习节点表示，但在多跳组合推理上存在过度平滑的问题。知识表示学习的系统综述可参考文献[22]。")
    add_para(doc,
        "近年来，大语言模型与知识图谱的结合成为新的方向。GraphRAG[14]先对文本语料构建实体图，再在图上做社区摘要和查询；"
        "Think-on-Graph[15]让大语言模型在知识图谱上迭代地探索和回溯，把图结构作为可检查的推理轨迹。这些工作说明，"
        "把符号结构与语义模型结合起来，比单独依赖参数化知识更可靠。但已有系统通常面向大规模语料和在线模型，"
        "在一个课程项目中同时把搜索、校准和证据校验做完整，仍然需要不少工程工作。")

    doc.add_heading("2.2 启发式搜索与进化算法", level=2)
    add_para(doc,
        "A* 搜索由 Hart 等[16]提出，它用 f(n)=g(n)+h(n) 对节点排序，其中 g(n) 是从起点到 n 的实际代价，h(n) 是到目标的估计代价。"
        "当 h(n) 可采纳（不高估真实代价）时，A* 能保证找到最优路径；在知识图谱问答中，目标实体事先未知，"
        "启发函数只能估计“还需要多少代价才能到达一个类型匹配的答案”，因此本文使用加权 A*，不追求严格最优，"
        "而是把它当作语义引导的最佳优先搜索。MCTS 通过选择、扩展、模拟、回传四个阶段在搜索树上做有偏采样[17]，"
        "UCT 用访问次数平衡探索与利用；AlphaGo 把 MCTS 与策略/价值网络结合，在围棋上取得了突破[18]。"
        "本文用 PUCT 把语义先验注入 MCTS，并用终端类型匹配和路径语义分数构造奖励。")
    add_para(doc,
        "遗传算法由 Holland[19]提出，它以种群为单位在离散空间中进行选择、交叉和变异。本文的染色体是长度等于跳数的关系序列；"
        "给定起点和关系序列，可以解码出一条路径。由于交叉和变异可能产生不在图谱中的关系序列，算法需要在解码失败时做修复："
        "从当前节点按语义先验选择一个合法的出边关系，替换失败位置，再继续解码。遗传算法的适应度由语义一致性、边置信度、"
        "答案类型匹配和路径特异性组成；当校准器可用时，也可以直接使用校准概率。")

    doc.add_heading("2.3 语义引导与检索增强", level=2)
    add_para(doc,
        "大语言模型通过上下文学习和思维链提示展现出多步推理潜力[7]，但其参数化知识存在时效性和长尾覆盖问题[6]，"
        "在知识密集型任务中可能生成与事实不符的内容[5]。检索增强生成[11]通过外部检索器引入非参数化知识，"
        "稠密段落检索[12]和自反思检索[13]进一步提升了检索与生成之间的配合。RAG 的综述可参考文献[26]。"
        "在知识图谱场景中，GraphRAG[14]和 Think-on-Graph[15]把图结构引入检索或推理过程，为本文提供了直接启发。")
    add_para(doc,
        "本文的语义引导模块是一个可插拔接口：给定问题、当前实体和候选关系，输出候选关系的概率分布。"
        "真实大模型可以通过提示词返回同样的分布；课程环境的离线实现使用字符 n-gram TF-IDF 计算问题与关系描述的相似度，"
        "再经 softmax 得到分布。检索增强方面，本文的 RAG 基线是一个轻量模拟：它逐跳检索证据段落，用束搜索拼接路径，"
        "但不直接使用知识图谱的邻接关系。因此，RAG 基线可能采纳与图谱不一致的证据，这正是第 4.4 节要度量的现象。"
        "需要强调，这个基线不等同于真实 LLM+RAG 的性能；它的作用是提供一个“只依赖检索、不做符号校验”的对照。")

    doc.add_heading("2.4 开发环境与工具", level=2)
    add_para(doc,
        "系统在 Windows 11、Intel Core i7-14700HX（28 个逻辑处理器）、Python 3.12.14 上开发和测试，不使用 GPU。"
        "Web 后端只使用 Python 标准库（http.server、json、pathlib 等），前端使用 HTML5、CSS3 和原生 JavaScript，"
        "不依赖 CDN 或前端框架。选择标准库后端的原因有两点：一是课程环境不保证 Flask、FastAPI 等框架已安装，"
        "标准库可以降低复现门槛；二是本系统是单机演示，标准库的线程服务器足以支撑页面请求。实验与绘图脚本使用 Python，"
        "图表由 Pillow 绘制，本文档由 python-docx 生成；这两个库只用于生成交付物，Web 系统运行时不依赖它们。")
    add_para(doc,
        "代码按功能拆分为 kgqa 包（图数据、问题理解、语义、搜索、特征、校准、检索、主流程）、web 目录（前端）、"
        "scripts 目录（数据生成、实验、绘图、文档）、data 目录（图谱与问题）、results 目录（实验结果与校准器参数）"
        "和 tests 目录（冒烟测试）。这样的结构便于把算法模块单独替换，也便于在报告中定位每个数字的来源。")

    doc.add_heading("2.5 数据集来源与构建", level=2)
    add_para(doc,
        "课程项目没有直接使用 WebQSP 或 CWQ 的全量数据，主要原因有三：公开数据的下载、实体链接和关系对齐需要额外处理；"
        "课程环境无法稳定调用大模型做端到端评测；在有限时间内，合成数据更容易控制变量，便于比较算法。"
        "需要明确的是，合成图谱不对应真实世界事实，不能用于事实问答；它的作用是构造一个分支因子可控、答案路径唯一、"
        "关系歧义可调的测试环境。图谱与问题由固定随机种子生成，生成脚本为 scripts/generate_data.py。")
    add_para(doc,
        f"合成学术知识图谱包含 {DS['kg']['n_entities']} 个实体，其中研究人员 200 个、机构 40 个、城市 20 个、"
        f"研究主题 80 个、会议/期刊 20 个、论文 300 篇；关系 {DS['kg']['n_relations']} 种，三元组 "
        f"{DS['kg']['n_triples']:,} 条。关系分为两类：功能关系包括“就职于”“导师”“主研究领域”“第一作者”“发表于”“位于”，"
        "每个头实体在对应关系上只有一个尾实体；非功能关系包括“研究领域”“作者”“涉及主题”“合作者”“曾就职于”，"
        "用作干扰边，增加分支和歧义。表 1 给出了数据规模。")
    add_table(doc, "表 1  合成学术知识图谱与问题集统计",
        ["项目", "数值"],
        [
            ["实体总数", f"{DS['kg']['n_entities']}"],
            ["关系类型数", f"{DS['kg']['n_relations']}"],
            ["三元组数", f"{DS['kg']['n_triples']:,}"],
            ["问题总数", f"{DS['n_dev'] + DS['n_test']}"],
            ["开发集 / 测试集", f"{DS['n_dev']} / {DS['n_test']}"],
            ["测试集 1/2/3 跳", f"{DS['test_by_hop']['1']} / {DS['test_by_hop']['2']} / {DS['test_by_hop']['3']}"],
            ["干净证据 / 额外噪声证据", f"{DS['corpus_clean']:,} / {DS['corpus_noisy']}"],
        ],
        [7.0, 7.8],
        align=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER])
    add_para(doc,
        "问题由模板生成。每个跳数有 5 个模板，每个模板取 30 道，共 150 道/跳；前 50 道作为开发集，后 100 道作为测试集，"
        "因此开发集 150 道、测试集 300 道，测试集中 1/2/3 跳各 100 道。表 2 给出三个跳数的模板示例。"
        "为了不把标准关系序列泄露给搜索器，问题分析模块只提供跳数和答案类型，不把模板中的关系序列直接传给 A*、MCTS 或遗传算法；"
        "关系选择仍由语义先验、搜索代价和校准器共同决定。")
    add_table(doc, "表 2  问题模板示例",
        ["跳数", "问题示例", "标准关系序列", "答案类型"],
        [
            ["1", "康夏轩的主研究领域是什么？", "主研究领域", "研究主题"],
            ["2", "康夏轩的导师就职于哪所机构？", "导师 → 就职于", "机构"],
            ["3", "论文《图注意力机制在联邦学习中的应用》的第一作者的导师就职于哪所机构？",
             "第一作者 → 导师 → 就职于", "机构"],
        ],
        [1.3, 7.6, 4.2, 2.2],
        align=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT,
               WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER])

    # 三、算法设计与实现
    doc.add_heading("三、算法设计与实现", level=1)
    doc.add_heading("3.1 总体架构", level=2)
    add_para(doc,
        "系统由四个算法模块和前端/后端组成：问题理解与语义引导、混合路径搜索、小样本路径校准、对比式证据检索与校验。"
        "图 1 给出了总体架构。问题首先经过实体链接、跳数估计和答案类型识别，得到起点 e0、跳数 H 和答案类型 τ；"
        "语义引导模块为当前实体的候选关系给出概率分布；A* 与 MCTS 在图上生成候选路径，遗传算法在关系序列层面做重组；"
        "候选路径池经过校准器重排，得到最终答案与置信度；证据模块检索与路径匹配的文本证据，并校验三元组是否与可信图谱一致。")
    add_figure(doc, DOCS / "fig1_architecture.png", "图 1  KG-HybridQA 系统总体架构", 15.5)
    add_para(doc,
        "系统设计遵循三个原则。第一是可解释：每个答案都能回到一条由三元组组成的路径，路径上的每一步都有关系名和实体名；"
        "第二是可复现：数据生成、实验和绘图都有固定脚本，实验结果保存为 JSON 和 Markdown；第三是可替换：语义引导、校准器和检索器"
        "都通过独立的类或函数接入，替换为真实大模型或稠密检索器时不需要改动主流程。")

    doc.add_heading("3.2 问题理解与语义引导", level=2)
    add_para(doc,
        "实体链接采用别名倒排表：为每个实体的名称和别名建立索引，按别名长度从长到短匹配问题文本；如果多个实体在同一位置匹配，"
        "优先选择更长的别名和更靠前的位置。对于论文类实体，同时索引“论文《标题》”和“标题”两种形式。若没有精确匹配，"
        "则用字符二元组余弦相似度在实体名中做模糊匹配，阈值设为 0.55。跳数估计通过扫描关系线索完成，例如"
        "“导师的导师就职于”会匹配到“导师”“导师”“就职于”三个线索，因此跳数为 3；答案类型由“哪所机构”“哪座城市”"
        "“哪个会议或期刊”“谁”“研究领域”等疑问词判断。")
    add_para(doc,
        "语义引导模块为每个候选关系计算一个概率。设关系 r 的文档 d_r 由关系名、别名和描述拼接而成，问题 q 与 d_r 都用字符"
        "二元组 TF-IDF 表示，余弦相似度为 sim(q,d_r)。考虑到关系名和别名在问题中直接出现时应当获得更高权重，定义得分")
    add_formula(doc, [
        ("z", None), ("r", "sub"), (" = 2.5·sim(q, d", None), ("r", "sub"),
        (") + 0.30·I[name", None), ("r", "sub"), (" ∈ q] + 0.02·Σ", None),
        ("a∈aliases(r)", "sub"), (" |a|·I[a ∈ q] + 0.10·log(1+f", None), ("r", "sub"), (")/N", None),
    ])
    add_para(doc, "其中 f_r 是关系 r 在训练图谱中的出现次数，N 是三元组总数。候选关系的概率由 softmax 得到：")
    add_formula(doc, [
        ("p", None), ("r", "sub"), (" = exp(z", None), ("r", "sub"), ("/τ) / Σ", None),
        ("r'", "sub"), (" exp(z", None), ("r'", "sub"), ("/τ)，τ = 0.45", None),
    ])
    add_para(doc,
        "这个分布作为 A* 的启发、MCTS 的先验概率和遗传算法的变异分布。需要指出，字符 n-gram 只能利用词面重叠，"
        "不能真正理解关系之间的语义差别；例如在“X 的导师的导师就职于哪所机构”中，第一步的候选关系同时包含“导师”和“就职于”，"
        "语义先验给出的概率比较接近，单靠先验无法判断关系顺序，必须结合路径约束、搜索代价和校准器。"
        "如果接入真实大模型，只需实现同一个 SemanticScorer 接口，让模型返回候选关系的概率分布即可；"
        "本文的实验结果反映的是离线语义先验与搜索、校准的配合，而不是大模型本身的能力。")
    add_para(doc,
        "以测试集中的问题“论文《融合多任务学习的链接预测模型》的第一作者的导师就职于哪所机构？”为例，"
        "起点实体是论文，跳数为 3，答案类型为机构。第一步的候选关系包括“第一作者”“作者”“涉及主题”“发表于”，"
        "语义先验给“第一作者”最高概率（约 0.75），给“作者”约 0.19；这比单纯依赖边置信度更接近问题意图。"
        "当然，模型仍需要在后续步骤中处理“导师”“就职于”等关系，并把路径约束和证据分数结合起来。")

    doc.add_heading("3.3 混合路径搜索", level=2)
    add_para(doc,
        "设问题分析得到起点 e0、跳数 H 和答案类型 τ。A* 的节点表示当前实体与已走路径；g(n) 是路径代价，"
        "由边置信度和该步关系的语义概率组成；h(n) 是剩余代价的估计。本文采用如下形式：")
    add_formula(doc, [
        ("g(n) = Σ", None), ("e∈path(n)", "sub"), (" [−ln w", None), ("e", "sub"),
        (" + 0.6(1−p", None), ("e", "sub"), (")]", None),
    ])
    add_formula(doc, [
        ("h(n) = λ(H−d(n))(1−max", None), ("r", "sub"), (" p(r|q,n)) + (1−λ)(H−d(n))·0.1", None),
    ])
    add_formula(doc, [("f(n) = g(n) + h(n)，λ = 0.7", None)])
    add_para(doc,
        "其中 w_e 是边置信度，p_e 是关系 e 的语义概率，d(n) 是当前深度。由于 h(n) 不是严格可采纳的，A* 不保证找到全局最优路径；"
        "本文把它当作加权最佳优先搜索，预算设为 40 次扩展。A* 维护优先队列，按 f(n) 从小到大扩展；当路径到达 H 跳且终点类型为 τ 时，"
        "进入候选池；为避免重复，算法记录已扩展的路径键。A* 的优点是能利用语义先验快速聚焦到高概率关系，"
        "缺点是在语义先验偏差较大时可能过早放弃正确分支，因此需要 MCTS 和遗传算法补充多样性。")
    add_para(doc,
        "MCTS 在搜索树上做 40 次模拟。每个节点维护访问次数 N、累计奖励 Q、先验 P 和未扩展动作。选择阶段使用 PUCT：")
    add_formula(doc, [
        ("a* = argmax", None), ("a", "sub"), (" [Q(s,a) + c·P(s,a)·√N(s)/(1+N(s,a))]，c = 1.4", None),
    ])
    add_para(doc,
        "选择阶段按 PUCT 选子节点；扩展阶段从该节点的未尝试动作中取一个；模拟阶段以 0.75 的概率选择先验最大的动作、"
        "以 0.25 的概率按先验采样，直到 H 跳；回传阶段更新路径上所有节点的 N 和 Q。奖励定义为：若终点类型匹配 τ，"
        "则 r = 0.7 + 0.2·mean p + 0.1·mean w；否则 r = 0。MCTS 的输出是访问次数较多的终端路径。"
        "与 A* 相比，MCTS 不依赖可采纳的启发函数，更适合分支因子大、跳数深的场景；它的代价是模拟次数受预算限制，"
        "在 3 跳问题上可能出现“访问次数分散、正确路径未被充分访问”的情况。")
    add_para(doc,
        "遗传算法把候选路径编码为关系序列。给定起点，关系序列可以解码为路径：每一步在当前节点的出边中查找对应关系，"
        "如果同一关系有多个尾实体，取置信度最高的一条；如果某一步不存在对应关系，则解码失败。初始种群由 A*/MCTS 候选和"
        "随机路径组成，随机路径也按语义先验采样。每一代用锦标赛选择父代，做单点交叉，并以 0.35 的概率变异；变异时从当前节点的"
        "合法出边中按语义先验选择一个新关系。交叉和变异后都要修复：从失败位置开始，按语义先验选择合法关系，直到长度恢复到 H。"
        "种群大小为 12，迭代 6 代，保留 2 个精英。适应度在有校准器时使用校准概率；否则使用未校准综合分，并对终点类型不匹配"
        "扣 0.5。")
    add_para(doc,
        "三者的协同方式是：A* 与 MCTS 负责生成高质量候选，遗传算法在候选池上做关系序列的重组，校准器负责最终排序。"
        "完整框架的预算为 A* 40 次扩展、MCTS 40 次模拟、遗传算法 12×6；如果候选池为空，使用 BFS 兜底（1500 次扩展）。"
        "这样设置的原因是：完整框架同时运行多个搜索器，如果每个搜索器都使用与单独基线相同的预算，总计算量会明显偏高；"
        "缩小单模块预算后，完整框架的平均访问实体数仍低于 BFS 和 A*（见表 4），但高于纯 MCTS 和 RAG。"
        "这是一个准确率、置信度与搜索规模之间的折中，后文会结合实验结果讨论。")

    doc.add_heading("3.4 小样本路径校准", level=2)
    add_para(doc,
        "真实场景中标注数据稀缺，手工设计的路径打分权重很难适应新的图谱和问题分布。本文设计了一个轻量校准模块："
        "在 150 道开发集问题上生成候选路径，并为每道题加入金标准路径；每条路径提取 12 维特征，标签为“终点是否等于金标准答案”。"
        "特征包括：语义均值、最小语义概率、平均边置信度、最小边置信度、路径长度、起点出度、平均出度、终点出度、"
        "答案类型匹配、关系稀有度、证据均值和对比分数。出度做对数归一化，长度按最大跳数归一化。"
        "小样本场景也可以采用元学习（如 MAML）来学习初始化[21]，但本文选择轻量逻辑回归以降低实现复杂度。")
    add_para(doc,
        "校准器使用带 L2 正则的逻辑回归[23]，模型为")
    add_formula(doc, [("P(y=1|x) = σ(w", None), ("T", "sup"), ("x + b)", None)])
    add_para(doc,
        "其中 x 是标准化后的特征向量，σ 是 sigmoid 函数。训练时使用类别权重缓解正负样本不平衡，L2 系数 0.08，"
        "学习率 0.05，迭代 600 轮。候选级概率用于候选路径排序；为了让最终置信度更接近“被选中答案的命中率”，"
        "本文在候选级模型之上再做一维 Platt 缩放[24]：")
    add_formula(doc, [("c = σ(a·p + b)", None)])
    add_para(doc,
        "其中 p 是候选级模型给 top-1 候选的概率，a、b 在开发集的 top-1 结果上拟合。这样做的原因是：候选级模型的训练样本中"
        "负例远多于正例，直接输出的概率会偏低；Platt 缩放只使用两道参数，可以在小样本上把“被选中候选”的概率映射到实际命中率。"
        f"在本文的实验中，完整校准器在测试集上的 ECE 为 {M['Hybrid']['ece']:.3f}，而未校准打分的 ECE 为 "
        f"{A['w/o calibration']['ece']:.3f}。")
    add_para(doc,
        "校准器的权重也提供了一些可解释性。以完整模型为例，语义均值（0.596）、最小边置信度（0.610）、关系稀有度（0.627）、"
        "对比分数（0.518）和答案类型匹配（0.469）的权重较大，说明语义、置信度、关系特异性和证据对比是主要信号；"
        "路径长度和起点出度的权重较小。需要说明的是，这些权重是在合成数据上学习的，不能直接解释为真实场景中的特征重要性。"
        "此外，开发集与测试集来自同一合成分布，ECE 可能偏乐观；更严格的评估需要交叉验证和来自不同分布的测试集。")

    doc.add_heading("3.5 对比式证据检索与幻觉抑制", level=2)
    add_para(doc,
        "证据模块为每条三元组生成一句证据文本，例如“张春竹的导师是余夏杰”，共 3,319 条干净证据。检索时用字符二元组 TF-IDF "
        "表示问题和证据，按余弦相似度排序。为了区分“支持路径的证据”和“看似相关但关系不同的负证据”，本文构造对比分数："
        "正证据是路径上的三元组，负证据是与正证据同头、同关系但尾实体不同的三元组；对比分数定义为")
    add_formula(doc, [
        ("s", None), ("contrast", "sub"), ("(p) = (1/|p|)Σ", None), ("t∈p", "sub"),
        (" sim(q,d", None), ("t", "sub"), (") − max", None), ("t'∈N(p)", "sub"),
        (" sim(q,d", None), ("t'", "sub"), (")", None),
    ])
    add_para(doc,
        "该分数越高，说明路径上的证据与问题更匹配、同时与容易混淆的负证据区分得越开。在生成阶段，系统检查证据三元组是否在可信图谱中："
        "如果不在，就丢弃该证据；如果路径没有有效证据，则回退到符号路径的解释。本文没有调用生成式大模型，而是用校验后的路径生成"
        "模板化解释；这样做避免了生成阶段的二次幻觉，但也使回答不如自由文本自然。如果接入 LLM，生成阶段应要求答案附带路径和证据，"
        "并用蕴含或一致性检查；低置信度样本可以标记为“需人工复核”。")
    add_para(doc,
        "本文用“错误证据率”作为幻觉抑制的代理指标：输出推理链或最终采用的证据中，出现与可信图谱不一致三元组的样本比例。"
        "这个指标不是人工评估的幻觉率，而是自动、可复现的检查。为了检验证据校验的作用，本文在干净语料之外，对 20% 的三元组"
        "构造同头、同关系、尾实体类型相同但实体错误的负证据，共 655 条；这些负证据在词面上与正证据几乎相同，"
        "只有尾实体不同。如果系统只做相似度检索，很容易采纳；如果系统做图谱校验，就能拒绝。")

    doc.add_heading("3.6 系统实现", level=2)
    add_para(doc,
        "后端由 app.py 提供，使用 ThreadingHTTPServer 处理并发请求，提供静态文件和 REST 接口。前端是单页应用，"
        "由 index.html、style.css 和 app.js 组成：左侧是问题输入、方法选择、算法开关和数据集概览，右侧是答案、推理路径、"
        "证据、搜索统计和候选路径；点击“对比实验”会在同一问题上运行 7 种配置，点击“图谱浏览”可以按实体名检索并查看出边。"
        "所有接口返回 JSON，前端用 fetch 调用，不依赖任何前端框架。")
    add_table(doc, "表 3  系统主要 REST 接口",
        ["方法", "路径", "功能"],
        [
            ["GET", "/api/health", "健康检查"],
            ["GET", "/api/meta", "数据规模、示例问题、关系列表"],
            ["GET", "/api/random_question", "随机测试问题（含演示参考答案）"],
            ["GET", "/api/entity_search?q=", "按实体名检索"],
            ["GET", "/api/entity?id=", "查看实体出边"],
            ["POST", "/api/answer", "单方法推理，返回答案、路径、证据与搜索统计"],
            ["POST", "/api/compare", "同一问题下运行 7 种配置并返回对比表"],
        ],
        [1.8, 5.2, 8.0],
        align=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT])
    add_para(doc,
        "运行方式为：在项目根目录执行 python app.py --port 8000，然后在浏览器打开 http://127.0.0.1:8000。"
        "复现实验执行 python scripts/run_experiment.py，测试执行 python -m unittest discover -s tests -v。"
        "项目同时提供 docs/DEMO_SCRIPT.md，给出 1 分钟演示视频的录制脚本；演示视频随报告提交。"
        "完整源代码、数据、实验脚本和结果已整理进仓库；报告封面的 GitHub 地址在提交前填写。"
        "在工程细节上，后端对请求体做 JSON 解析和异常捕获，静态文件服务做了路径越界检查，中文输出统一使用 UTF-8；"
        "测试用例覆盖实体链接、跳数估计、混合框架答案、RAG 答案和 ECE 计算。")

    # 四、测试结果与分析
    doc.add_heading("四、测试结果与分析", level=1)
    doc.add_heading("4.1 实验设置", level=2)
    add_para(doc,
        f"实验在 {DS['n_test']} 道测试问题上进行，1/2/3 跳各 100 道；开发集 {DS['n_dev']} 道只用于训练校准器，不参与测试。"
        "评价指标包括：Hits@1（答案命中率）、路径 F1（预测路径三元组集合与金标准路径三元组集合的 F1）、平均访问实体数（搜索规模）、"
        "ECE（置信度校准误差）[20]、错误证据率和平均单题耗时。路径 F1 的计算方式是：把预测路径的三元组集合记为 P，"
        "金标准路径的三元组集合记为 G，先算精确率和召回率，再算 F1；如果答案错误或没有返回路径，F1 记为 0。"
        "ECE 使用 10 个等宽分箱，按每个分箱的样本比例加权，比较分箱内的平均置信度与平均准确率。")
    add_para(doc,
        "对比方法包括：BFS、A*（无语义）、MCTS（无语义）、A*+语义、MCTS+语义、RAG 和完整框架。所有方法共享问题分析给出的"
        "跳数和答案类型，不共享金标准关系序列；因此比较的是在相同结构约束下的路径搜索与排序能力。单独基线的 A* 预算为 120 次扩展，"
        "MCTS 为 80 次模拟；完整框架为 A* 40 次扩展、MCTS 40 次模拟、遗传算法 12×6。RAG 基线使用束宽 3、每步检索 top-6 证据，"
        "用检索相似度和关系语义先验打分。需要说明，RAG 的束搜索直接以证据段落为动作来源，不限制候选三元组必须在图谱中，"
        "因此它可能采纳错误证据；这正是错误证据率要度量的现象。")
    add_para(doc,
        "实验环境为 Windows 11、Intel Core i7-14700HX、Python 3.12.14，单线程运行。所有指标均在测试集上计算，"
        "没有使用测试集做超参数选择。由于只有一个合成数据集、测试集规模为 300，本文只报告描述性统计，不做显著性检验；"
        "这也是结果解释时需要注意的局限。")

    doc.add_heading("4.2 对比实验", level=2)
    add_para(doc,
        "表 4 和图 2 给出了主对比结果。完整框架的 Hits@1 为 1.000，路径 F1 为 1.000，平均访问实体数为 40.0，ECE 为 0.042；"
        "BFS 的 Hits@1 为 0.873，A* 为 0.877，MCTS 为 0.727，A*+语义为 1.000，MCTS+语义为 0.997，RAG 为 0.903。"
        "从命中率看，完整框架与 A*+语义并列最高，MCTS+语义紧随其后；从路径质量看，完整框架和 A*+语义的路径 F1 都达到 1.000；"
        "从搜索规模看，完整框架低于 BFS 和 A*，但高于 MCTS+语义和 RAG；从置信度校准看，完整框架的 ECE 明显低于所有基线。")
    add_table(doc, "表 4  测试集主对比结果",
        ["方法", "Hits@1", "路径 F1", "平均访问实体数", "ECE"],
        [[M[k]["name"], f"{M[k]['hits1']:.3f}", f"{M[k]['path_f1']:.3f}",
          f"{M[k]['avg_nodes']:.1f}", f"{M[k]['ece']:.3f}"]
         for k in ["BFS", "A*", "MCTS", "A*+语义", "MCTS+语义", "RAG", "Hybrid"]],
        [3.6, 2.8, 2.9, 3.4, 2.3],
        align=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 4)
    add_figure(doc, DOCS / "fig2_main_results.png", "图 2  不同方法在测试集上的命中率与搜索规模", 15.5)
    add_para(doc,
        "表 4 中有几个值得注意的现象。第一，语义引导对 A* 的提升非常明显：A* 从 0.877 提升到 1.000，说明在候选关系存在歧义时，"
        "语义先验能帮助搜索器优先扩展正确关系；MCTS+语义也从 0.727 提升到 0.997，同时平均访问实体数从 26.6 降到 22.1，"
        "说明语义先验不仅提高了命中率，还让模拟更集中。第二，完整框架的命中率与 A*+语义相同，但 ECE 从 0.268 降到 0.042，"
        "说明校准模块的主要贡献在置信度，而不是在候选生成。第三，完整框架的平均访问实体数（40.0）高于 MCTS+语义（22.1）和 RAG（16.7），"
        "这是因为完整框架同时运行 A*、MCTS 和遗传算法；如果只追求搜索规模，MCTS+语义更合适；如果还要可信的置信度和证据，"
        "完整框架的额外开销是可以接受的。第四，MCTS 的 ECE（0.254）低于 A*（0.360），但它的命中率只有 0.727；这提醒我们不能只看 ECE，"
        "低 ECE 可能来自“过度保守”的置信度，而不是准确的预测。")
    add_para(doc,
        "RAG 基线在 1 跳问题上全部答对，在 2 跳和 3 跳上的命中率分别为 0.75 和 0.96。3 跳高于 2 跳，主要是因为 3 跳问题多以论文标题"
        "开头，论文标题是强锚点，检索更容易定位；2 跳问题多以人物开头，人物的出边多、干扰关系多，检索更容易被“作者”“合作者”等关系"
        "带偏。这个现象说明，检索增强的效果与问题的实体类型和关系分布密切相关，不能简单地说“跳数越多越难”。"
        f"完整框架的平均单题耗时约为 {M['Hybrid']['avg_latency_ms']:.1f} ms，BFS 约为 {M['BFS']['avg_latency_ms']:.1f} ms，"
        f"A* 约为 {M['A*']['avg_latency_ms']:.1f} ms，RAG 约为 {M['RAG']['avg_latency_ms']:.1f} ms；完整框架比单搜索器慢，"
        "但在单机演示中可以接受。")

    doc.add_heading("4.3 消融实验", level=2)
    add_para(doc,
        "表 5 给出了消融结果。去掉小样本校准后，Hits@1 从 1.000 降到 0.923，ECE 从 0.042 升到 0.183，是所有消融中影响最大的。"
        "这说明在候选池已经包含正确路径的情况下，排序和置信度校准是主要瓶颈；未校准的手工加权分数虽然能给出一个排名，"
        "但不能稳定地把正确路径排到第一，也不能给出可靠的置信度。去掉语义引导后，Hits@1 降到 0.997，ECE 略升到 0.045，"
        "平均访问实体数降到 36.3；也就是说，在完整框架中，语义引导只影响 1 道题，但它的存在让 A* 单独使用时表现更好。"
        "去掉遗传算法后，Hits@1 仍为 1.000，ECE 为 0.042，平均访问实体数 39.8；遗传算法在当前配置下没有带来可测的收益。"
        "去掉对比检索后，Hits@1 为 0.997，ECE 为 0.039；对比特征在干净数据上没有稳定改善准确率，其作用主要在噪声实验中的证据校验。")
    add_table(doc, "表 5  消融实验结果",
        ["设置", "Hits@1", "路径 F1", "平均访问实体数", "ECE"],
        [["完整框架", f"{M['Hybrid']['hits1']:.3f}", f"{M['Hybrid']['path_f1']:.3f}",
          f"{M['Hybrid']['avg_nodes']:.1f}", f"{M['Hybrid']['ece']:.3f}"]] +
        [[A[k]["name"], f"{A[k]['hits1']:.3f}", f"{A[k]['path_f1']:.3f}",
          f"{A[k]['avg_nodes']:.1f}", f"{A[k]['ece']:.3f}"]
         for k in ["w/o semantic", "w/o GA", "w/o calibration", "w/o contrastive"]],
        [4.2, 2.7, 2.8, 3.2, 2.2],
        align=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 4)
    add_para(doc,
        "这组结果说明，不能把“模块多”直接等同于“效果好”。在本文的合成数据上，语义引导和校准是关键：语义引导让搜索器在候选关系歧义时"
        "选对方向，校准器把正确路径排到第一位并给出可靠置信度；遗传算法和对比检索的边际收益有限。可能的原因包括："
        "（1）图谱规模较小、关系词面直接出现在问题中，A* 和 MCTS 在 40 次预算内已经能找到正确路径；"
        "（2）遗传算法的染色体是关系序列，交叉和变异后的候选与 A*/MCTS 重叠较多，候选池的多样性没有显著增加；"
        "（3）对比检索在干净语料上主要提供排序信号，而正确路径的语义分数已经较高，额外信号的区分度有限；"
        "（4）完整框架的校准器使用了语义、置信度、关系稀有度和证据等特征，部分吸收了语义引导和对比检索的贡献。"
        "这些解释需要在更大规模、更多歧义的数据上进一步验证。")

    doc.add_heading("4.4 噪声证据鲁棒性", level=2)
    add_para(doc,
        f"在干净语料上，RAG 的 Hits@1 为 {M['RAG']['hits1']:.3f}；加入 655 条错误证据后，RAG 的 Hits@1 降到 "
        f"{N['RAG (噪声证据)']['hits1']:.3f}，错误证据率为 {N['RAG (噪声证据)']['invalid_evidence_rate']:.3f}。"
        f"完整框架在干净语料上的 Hits@1 为 {M['Hybrid']['hits1']:.3f}；在噪声语料上，无论是否启用证据校验，"
        f"Hits@1 都是 {N['Hybrid (有校验)']['hits1']:.3f}，但错误证据率从 {N['Hybrid (无校验)']['invalid_evidence_rate']:.3f} "
        f"降到 {N['Hybrid (有校验)']['invalid_evidence_rate']:.3f}。这说明证据校验主要改善的是输出证据链的可信度，而不是答案准确率；"
        "答案来自图谱搜索，证据校验负责在解释阶段拒绝与图谱冲突的叙述。")
    add_table(doc, "表 6  噪声证据鲁棒性实验结果",
        ["设置", "Hits@1", "错误证据率", "平均访问实体数"],
        [[N[k]["name"], f"{N[k]['hits1']:.3f}", f"{N[k]['invalid_evidence_rate']:.3f}",
          f"{N[k]['avg_nodes']:.1f}"] for k in ["RAG (噪声证据)", "Hybrid (无校验)", "Hybrid (有校验)"]],
        [5.2, 2.8, 3.2, 3.4],
        align=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 3)
    add_figure(doc, DOCS / "fig3_noise.png", "图 3  噪声证据条件下的命中率与错误证据率", 14.5)
    add_para(doc,
        "完整框架在噪声语料上的 Hits@1 从 1.000 降到 0.990，说明噪声证据仍通过校准特征影响了排序。原因在于：当前实现先用检索语料"
        "计算证据均值和对比分数，再把它们送入校准器；证据校验是在排序之后才执行的，因此噪声会先污染校准特征，再影响候选排序。"
        "这是一个设计上的疏漏，也是本文的一个教训：如果证据校验要在“可靠性”上起作用，就应该在特征计算之前过滤证据，"
        "或者让校准器在噪声语料上训练。后续可以比较“先校验再校准”和“先校准再校验”两种顺序。"
        "此外，本文的噪声是人工构造的同头同关系错误尾实体，真实场景中的噪声还包括过时事实、实体歧义、段落级噪声等，"
        "因此表 6 的绝对数值不能直接外推到真实检索系统。")

    doc.add_heading("4.5 案例与错误分析", level=2)
    add_para(doc,
        "表 7 给出了两个典型案例。第一个是完整框架答对的三跳问题：问题问论文第一作者的导师就职于哪所机构，"
        "系统给出的路径是“第一作者→张春竹，导师→余夏杰，就职于→雁回大学人工智能学院”，置信度为 0.938，"
        "与金标准一致。第二个是去掉语义引导后的一个错误案例：系统把“第一作者”走成了“作者”，找到另一位研究人员，"
        "再沿“导师→就职于”走到中原科技大学计算机学院，置信度仍有 0.885。这个错误说明，关系语义的细微差别（“第一作者”与“作者”）"
        "会导致完全不同的推理链；语义引导在第一步就把概率放在“第一作者”上，对避免这种错误很重要。置信度高但答案错误，"
        "比“不确定”更危险，系统应当对这类样本设置人工复核或降级策略。")
    add_table(doc, "表 7  典型案例",
        ["项目", "案例一（完整框架）", "案例二（去语义引导）"],
        [
            ["问题", "论文《融合多任务学习的链接预测模型》的第一作者的导师就职于哪所机构？",
             "论文《基于自监督学习的机器学习推理框架》的第一作者的导师就职于哪所机构？"],
            ["金标准", "雁回大学人工智能学院", "望江大学人工智能学院"],
            ["系统答案", "雁回大学人工智能学院", "中原科技大学计算机学院"],
            ["路径", "第一作者→张春竹；导师→余夏杰；就职于→雁回大学人工智能学院",
             "作者→冯可安；导师→云雨然；就职于→中原科技大学计算机学院"],
            ["置信度", f"{EX[0]['confidence']:.3f}", f"{EX[1]['confidence']:.3f}"],
        ],
        [1.6, 7.0, 7.0],
        align=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=8.0)
    add_para(doc,
        "从错误类型看，本文的系统主要有三类错误：第一类是关系语义混淆，例如“第一作者”与“作者”、“主研究领域”与“研究领域”；"
        "第二类是实体链接歧义，当问题中出现多个相似名称时，最长匹配可能选错起点；第三类是子问题顺序错误，"
        "在“导师的导师就职于”这类问题中，模型可能先走“就职于”再走“导师”。本文的合成数据中实体名唯一，"
        "所以第二类错误很少；第一类和第三类在去掉语义引导或搜索预算不足时更容易出现。真实图谱中还会有同名实体、"
        "关系缺失和噪声边，这些都需要在后续工作中处理。")

    # 五、问题与改进思路
    doc.add_heading("五、问题与改进思路", level=1)
    doc.add_heading("5.1 实践中遇到的主要问题及解决办法", level=2)
    add_para(doc,
        "（1）搜索空间与候选爆炸。3 跳 BFS 在测试集上平均访问 53.9 个实体，人物节点的出度最高可达 10，"
        "“研究领域”“合作者”“曾就职于”等干扰关系进一步增加了分支。本文的解决办法是：在终点做答案类型约束；"
        "用 A*/MCTS 的预算限制扩展数量；对候选路径去重；只在候选池为空时使用 BFS 兜底。"
        "但完整框架仍平均访问 40.0 个实体，说明搜索规模还有压缩空间；后续可以尝试 beam search、图索引和更好的启发函数。")
    add_para(doc,
        "（2）语义先验的离线替代。课程环境没有稳定的大模型接口，字符 n-gram 只能利用词面重叠，无法理解关系顺序和细粒度语义。"
        "例如“导师的导师就职于”中，第一步同时包含“导师”和“就职于”，先验给出的概率接近；这时需要搜索和校准来补足。"
        "本文的解决办法是把语义模块抽象成接口，并在报告中明确离线替代的局限；后续可以接入真实大模型或关系抽取模型，"
        "比较不同语义先验对搜索的影响。")
    add_para(doc,
        "（3）校准器的小样本与过拟合。开发集只有 150 道，候选级训练样本约 842 条，正例约 312 条；"
        "如果直接用力模型，容易过拟合。本文使用带 L2 的逻辑回归、类别权重和 Platt 缩放，模型复杂度较低；"
        "但开发集和测试集来自同一分布，ECE 可能偏乐观。后续需要交叉验证、bootstrap 置信区间和在更难分布上的测试。")
    add_para(doc,
        "（4）遗传算法的无效染色体。关系序列交叉后可能无法在图谱中解码，本文用语义先验修复失败位置。"
        "但修复后的候选往往与已有候选重复，遗传算法的边际收益有限。后续可以尝试路径级交叉、基于图编辑的变异，"
        "或把校准器作为适应度函数并在更大规模数据上重新评估。")
    add_para(doc,
        "（5）证据语料与噪声构造。本文的语料由三元组模板生成，句子短、结构单一，检索相似度容易饱和；"
        "噪声是人工构造的同头同关系错误尾实体，虽然能检验校验机制，但和真实世界的噪声形态仍有差距。"
        "后续可以使用 Wikipedia 段落、真实问答数据集和更复杂的负样本构造。")
    add_para(doc,
        "（6）前后端工程。标准库后端没有数据库、认证和日志，适合课程演示，但不适合生产环境；"
        "前端没有使用图布局库，图谱浏览以实体出边列表为主。后续可以把后端迁移到 Flask/FastAPI，增加 SQLite 存储、"
        "请求日志和更完整的错误处理，把前端图谱浏览升级为力导向图或子图可视化。")

    doc.add_heading("5.2 不足与改进方向", level=2)
    add_para(doc,
        "本文的不足主要有四点。第一，数据是合成的，规模和难度都有限，结论不能直接外推到 WebQSP、CWQ 等真实数据集；"
        "第二，语义引导用离线先验替代，没有评测真实大模型；第三，没有与 TransE、RotatE、PRA、GraphRAG、Think-on-Graph 等"
        "更强的基线做系统比较；第四，没有人工评估和标注者一致性分析，错误证据率只是自动检查。")
    add_para(doc,
        "后续工作可以从四个方向推进：一是在 WebQSP/CWQ 的子集上复现实验，加入实体链接和关系对齐的误差分析；"
        "二是接入真实大模型，比较不同提示词、候选关系描述和概率输出对搜索的影响；三是加入图嵌入和图神经网络基线，"
        "研究结构信号与语义信号的互补；四是引入人工评估，考察答案正确性、路径可解释性和证据充分性，并分析标注者一致性。"
        "在系统层面，还可以加入跨本体、动态图谱和低资源语言的测试，检验校准与对比检索的迁移能力。")

    # 六、结论
    doc.add_heading("六、结论", level=1)
    doc.add_heading("6.1 工作总结", level=2)
    add_para(doc,
        "本文围绕知识图谱多跳推理，设计并实现了 KG-HybridQA 系统。系统把问题理解、语义引导、A* 与 MCTS 路径搜索、"
        "遗传算法精炼、小样本路径校准和对比式证据校验组织在同一推理闭环中；后端用 Python 标准库提供 REST 服务，"
        "前端用原生 HTML/CSS/JavaScript 实现交互，不依赖第三方包。为了可复现，本文构建了 660 个实体、11 种关系、"
        f"{DS['kg']['n_triples']:,} 条三元组的合成学术知识图谱和 450 道问题，在 300 道测试问题上进行了对比、消融和噪声实验。"
        f"完整框架的 Hits@1 为 {M['Hybrid']['hits1']:.3f}，路径 F1 为 {M['Hybrid']['path_f1']:.3f}，ECE 为 {M['Hybrid']['ece']:.3f}；"
        f"去掉小样本校准后 Hits@1 降到 {A['w/o calibration']['hits1']:.3f}，说明校准是当前设置下最重要的模块；"
        f"语义引导让单独 A* 从 {M['A*']['hits1']:.3f} 提升到 {M['A*+语义']['hits1']:.3f}；"
        f"噪声实验中，RAG 基线的错误证据率为 {N['RAG (噪声证据)']['invalid_evidence_rate']:.3f}，"
        f"完整框架启用证据校验后为 {N['Hybrid (有校验)']['invalid_evidence_rate']:.3f}。")
    doc.add_heading("6.2 实践体会", level=2)
    add_para(doc,
        "这次课程项目让我体会到，算法、数据和系统并不是割裂的。搜索算法写得再漂亮，如果问题分析把跳数估错、如果实体链接选错起点、"
        "如果校准器过拟合，最终答案仍然会错；反过来，一个简单的 A* 在语义先验和校准的帮助下，也可能比复杂的组合更有效。"
        "本文的消融实验给出了一个不太“好看”的结果：遗传算法没有带来准确率提升，对比检索在干净数据上贡献有限。"
        "一开始我希望每个模块都能显著提升指标，但实验告诉我，模块的价值取决于数据和预算；诚实地报告负结果，比把模块堆在一起更有意义。")
    add_para(doc,
        "另一个体会是工程细节的重要性。为了让系统能在没有第三方包的环境里运行，后端只用标准库；为了让前端不依赖 CDN，"
        "样式和脚本都放在本地；为了让结果能复现，数据、实验、校准器参数和图表都保存到文件。这些工作在论文里可能只占一小段，"
        "但它们决定了别人能不能跑起来、能不能相信报告里的数字。")
    doc.add_heading("6.3 局限与展望", level=2)
    add_para(doc,
        "本文的主要局限是数据合成、语义先验离线、基线不充分和缺少人工评估。尽管完整框架在合成测试集上达到了 1.000 的 Hits@1，"
        "这个数字不能说明它在真实图谱上同样有效；真实场景中的实体歧义、关系缺失、噪声证据和长尾问题，都会让任务更难。"
        "下一步，我计划在 WebQSP/CWQ 的子集上复现实验，接入真实大模型，并加入人工评估；同时，把证据校验提前到校准特征之前，"
        "检验“先校验再校准”是否能减少噪声对排序的影响。把一个能跑的课程项目继续做下去，比换一个更花哨的题目更有价值。")

    # 参考文献
    doc.add_heading("参 考 文 献", level=1)
    refs = [
        "Yih W, Chang M W, He X, et al. Semantic parsing via staged query graph generation: Question answering with knowledge base[C]//Proceedings of the 53rd Annual Meeting of the Association for Computational Linguistics. 2015: 1321-1331.",
        "Talmor A, Berant J. The web as a knowledge-base for answering complex questions[C]//Proceedings of the 2018 Conference of the North American Chapter of the Association for Computational Linguistics. 2018: 641-651.",
        "Sun H, Dhingra B, Zaheer M, et al. Open domain question answering using early fusion of knowledge bases and text[C]//Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing. 2018: 4231-4242.",
        "Sun H, Dhingra B, Zaheer M, et al. PullNet: Open domain question answering with iterative retrieval on knowledge bases and text[C]//Proceedings of EMNLP-IJCNLP. 2019: 2380-2390.",
        "Ji Z, Lee N, Frieske R, et al. Survey of hallucination in natural language generation[J]. ACM Computing Surveys, 2023, 55(12): 1-38.",
        "Petroni F, Rocktäschel T, Riedel S, et al. Language models as knowledge bases?[C]//Proceedings of EMNLP-IJCNLP. 2019: 2463-2473.",
        "Wei J, Wang X, Schuurmans D, et al. Chain-of-thought prompting elicits reasoning in large language models[C]//Advances in Neural Information Processing Systems. 2022: 24824-24837.",
        "Bordes A, Usunier N, Garcia-Durán A, et al. Translating embeddings for modeling multi-relational data[C]//Advances in Neural Information Processing Systems. 2013: 2787-2795.",
        "Sun Z, Deng Z H, Nie J Y, et al. RotatE: Knowledge graph embedding by relational rotation in complex space[C]//Proceedings of the International Conference on Learning Representations. 2019.",
        "Kipf T N, Welling M. Semi-supervised classification with graph convolutional networks[C]//Proceedings of the International Conference on Learning Representations. 2017.",
        "Lewis P, Perez E, Piktus A, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks[C]//Advances in Neural Information Processing Systems. 2020: 9459-9474.",
        "Karpukhin V, Oğuz B, Min S, et al. Dense passage retrieval for open-domain question answering[C]//Proceedings of EMNLP. 2020: 6769-6781.",
        "Asai A, Wu Z, Wang Y, et al. Self-RAG: Learning to retrieve, generate, and critique through self-reflection[C]//Proceedings of the International Conference on Learning Representations. 2024.",
        "Edge D, Trinh H, Cheng N, et al. From local to global: A graph RAG approach to query-focused summarization[EB/OL]. arXiv:2404.16130, 2024.",
        "Sun J, Xu C, Tang L, et al. Think-on-Graph: Deep and responsible reasoning of large language model on knowledge graph[C]//Proceedings of the International Conference on Learning Representations. 2024.",
        "Hart P E, Nilsson N J, Raphael B. A formal basis for the heuristic determination of minimum cost paths[J]. IEEE Transactions on Systems Science and Cybernetics, 1968, 4(2): 100-107.",
        "Kocsis L, Szepesvári C. Bandit based Monte-Carlo planning[C]//Proceedings of the European Conference on Machine Learning. 2006: 282-293.",
        "Silver D, Huang A, Maddison C J, et al. Mastering the game of Go with deep neural networks and tree search[J]. Nature, 2016, 529(7587): 484-489.",
        "Holland J H. Adaptation in Natural and Artificial Systems[M]. Ann Arbor: University of Michigan Press, 1975.",
        "Guo C, Pleiss G, Sun Y, et al. On calibration of modern neural networks[C]//Proceedings of the International Conference on Machine Learning. 2017: 1321-1330.",
        "Finn C, Abbeel P, Levine S. Model-agnostic meta-learning for fast adaptation of deep networks[C]//Proceedings of the International Conference on Machine Learning. 2017: 1126-1135.",
        "刘知远, 孙茂松, 林衍凯, 等. 知识表示学习研究进展[J]. 计算机研究与发展, 2016, 53(2): 247-261.",
        "李航. 统计学习方法[M]. 2版. 北京: 清华大学出版社, 2019.",
        "Platt J. Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods[M]//Advances in Large Margin Classifiers. Cambridge, MA: MIT Press, 1999: 61-74.",
        "Amodei D, Olah C, Steinhardt J, et al. Concrete problems in AI safety[EB/OL]. arXiv:1606.06565, 2016.",
        "Gao Y, Xiong Y, Gao X, et al. Retrieval-augmented generation for large language models: A survey[EB/OL]. arXiv:2312.10997, 2023.",
    ]
    for i, ref in enumerate(refs, 1):
        p = doc.add_paragraph(style="ReferenceText")
        r = p.add_run(f"[{i}] {ref}")
        set_run_font(r, size=9.5)

    p = doc.add_paragraph(style="BodyNoIndent")
    p.paragraph_format.space_before = Pt(8)
    r = p.add_run("项目源代码：")
    set_run_font(r, size=10.5, bold=True)
    r = p.add_run("https://github.com/（提交前填写）")
    set_run_font(r, size=10.5)
    p = doc.add_paragraph(style="BodyNoIndent")
    r = p.add_run("演示视频：")
    set_run_font(r, size=10.5, bold=True)
    r = p.add_run("随报告提交，约 1 分钟；录制脚本见项目 docs/DEMO_SCRIPT.md。")
    set_run_font(r, size=10.5)

    # 附录
    doc.add_heading("附录 A  核心代码与算法伪代码", level=1)
    doc.add_heading("A.1 核心文件", level=2)
    add_para(doc,
        "项目根目录为 kg_hybrid_qa。kgqa/graph.py 负责图谱加载、三元组索引和实体链接；kgqa/nlu.py 负责跳数、答案类型和关系线索；"
        "kgqa/semantic.py 提供语义引导接口和离线实现；kgqa/search.py 实现 BFS、A*、MCTS 和遗传算法；kgqa/features.py 与 "
        "kgqa/calibration.py 负责路径特征、逻辑回归和 Platt 缩放；kgqa/retrieval.py 负责证据语料、对比检索和校验；"
        "kgqa/pipeline.py 是主流程；app.py 是 Web 后端；web/ 是前端；scripts/ 包含数据生成、实验、绘图和文档脚本；"
        "data/ 与 results/ 保存数据与结果；tests/ 包含冒烟测试。")
    doc.add_heading("A.2 混合搜索伪代码", level=2)
    add_code_block(doc, [
        "输入: 知识图谱 G, 问题 q",
        "输出: 答案 a, 路径 p, 置信度 c",
        "1:  (e0, H, τ) ← Analyze(q, G)          // 实体链接、跳数、答案类型",
        "2:  P ← SemanticPrior(q, G)             // 候选关系概率",
        "3:  C_A ← A*(G, q, e0, H, τ, P)         // 预算 40 次扩展",
        "4:  C_M ← MCTS(G, q, e0, H, τ, P)       // 预算 40 次模拟",
        "5:  C_G ← GA(G, q, e0, H, τ, C_A ∪ C_M) // 种群 12，迭代 6 代",
        "6:  C ← dedup(C_A ∪ C_M ∪ C_G)",
        "7:  if C = ∅ then C ← BFS(G, q, e0, H, τ) end if",
        "8:  for each p ∈ C do φ(p) ← PathFeatures(p); s(p) ← Calibrator(φ(p)) end for",
        "9:  p* ← argmax_{p∈C} s(p)",
        "10: E ← RetrieveAndVerify(q, p*)          // 证据检索与图谱校验",
        "11: return (p*.terminal, p*, s(p*))",
    ], caption="算法 1  混合路径搜索与校准")
    doc.save(OUT)
    print(f"已生成 {OUT}")


if __name__ == "__main__":
    build()
