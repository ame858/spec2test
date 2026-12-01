"""按官方模板生成方案 DOCX，并用 Word 导出 PDF。

用法：py -3 tools/build_proposal.py
输出：docs/proposal/VeriSpec-竞赛方案.docx / .pdf
"""
import os
import json
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates", "proposal-template.docx")
if not os.path.exists(TPL):
    TPL = os.path.join(ROOT, "_scratch", "notice", "tpl.docx")
OUTDIR = os.path.join(ROOT, "docs", "proposal")
FIGDIR = os.path.join(OUTDIR, "figs")
DOCX = os.path.join(OUTDIR, "VeriSpec-竞赛方案.docx")
PDF = os.path.join(OUTDIR, "VeriSpec-竞赛方案.pdf")

BODY_FONT = "宋体"
HEAD_FONT = "宋体"
BODY_SIZE = Pt(12)      # 小四
H1_SIZE = Pt(16)        # 三号
H2_SIZE = Pt(14)        # 四号
H3_SIZE = Pt(12)        # 小四


def set_run(run, size=BODY_SIZE, bold=False, font=BODY_FONT, color=None):
    run.font.name = font
    run.font.size = size
    run.bold = bold
    if color:
        run.font.color.rgb = color
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), font)
    rFonts.set(qn("w:ascii"), font)
    rFonts.set(qn("w:hAnsi"), font)


def move_before_sectpr(doc, el):
    body = doc.element.body
    sectPr = body.find(qn("w:sectPr"))
    if sectPr is not None:
        sectPr.addprevious(el)


def body_par(doc, text="", style=None, size=BODY_SIZE, bold=False, align=None,
             indent=True, space_after=Pt(4)):
    p = doc.add_paragraph(style=style)
    move_before_sectpr(doc, p._p)
    p.paragraph_format.space_after = space_after
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    if align is not None:
        p.alignment = align
    for i, seg in enumerate((text or "").split("**")):
        if not seg:
            continue
        run = p.add_run(seg)
        set_run(run, size=size, bold=(bold or i % 2 == 1))
    return p


def heading(doc, text, level):
    style = "Heading %d" % level
    p = doc.add_paragraph(style=style)
    move_before_sectpr(doc, p._p)
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    run = p.add_run(text)
    set_run(run, size={1: H1_SIZE, 2: H2_SIZE, 3: H3_SIZE}[level],
            bold=True, font=HEAD_FONT)
    return p


def bullet(doc, text):
    p = doc.add_paragraph()
    move_before_sectpr(doc, p._p)
    p.paragraph_format.left_indent = Pt(18)
    p.paragraph_format.first_line_indent = Pt(-18)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    r0 = p.add_run("• ")
    set_run(r0)
    for i, seg in enumerate((text or "").split("**")):
        if seg:
            run = p.add_run(seg)
            set_run(run, bold=(i % 2 == 1))
    return p


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def table(doc, header, rows, widths=None, font=Pt(8.5), header_fill="D9E2F3"):
    t = doc.add_table(rows=1, cols=len(header))
    move_before_sectpr(doc, t._tbl)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(15.0 / 2.54 * 1440)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "808080")
        borders.append(el)
    tblPr.append(borders)
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(str(h))
        set_run(run, size=font, bold=True)
        shade(hdr[i], header_fill)
    # repeat header
    trPr = t.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            for j, seg in enumerate(str(val).split("**")):
                if seg:
                    run = p.add_run(seg)
                    set_run(run, size=font, bold=(j % 2 == 1))
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    for row in t.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    return t


def picture(doc, path, width_cm=15.0, caption=None):
    p = doc.add_paragraph()
    move_before_sectpr(doc, p._p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(path, width=Cm(width_cm))
    if caption:
        c = doc.add_paragraph()
        move_before_sectpr(doc, c._p)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_after = Pt(8)
        r = c.add_run(caption)
        set_run(r, size=Pt(9), color=RGBColor(0x59, 0x59, 0x59))


def toc_field(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t")
    t.text = "目录将在打开时更新"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(t)
    run._r.append(fld_end)
    return p


def remove(p):
    p._element.getparent().remove(p._element)


def remove_template_callout(doc, marker="更新整个目录"):
    """删除官方模板目录页的编辑提示气泡，避免进入最终交付物。"""
    for node in list(doc.element.iter()):
        if node.tag != qn("w:t") or marker not in (node.text or ""):
            continue
        container = node
        while container is not None and not container.tag.endswith("AlternateContent"):
            container = container.getparent()
        if container is not None and container.getparent() is not None:
            container.getparent().remove(container)
            return True
    return False


def configure_toc_styles(doc):
    """压缩目录样式，避免最后两个条目单独溢出到第二页。"""
    for name in ("toc 1", "toc 2", "toc 3"):
        try:
            style = doc.styles[name]
        except KeyError:
            continue
        style.font.name = BODY_FONT
        style.font.size = Pt(10)
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        r_pr = style._element.get_or_add_rPr()
        r_fonts = r_pr.find(qn("w:rFonts"))
        if r_fonts is None:
            r_fonts = OxmlElement("w:rFonts")
            r_pr.append(r_fonts)
        r_fonts.set(qn("w:eastAsia"), BODY_FONT)


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    doc = Document(TPL)
    remove_template_callout(doc)
    configure_toc_styles(doc)
    paras = list(doc.paragraphs)

    # --- 封面 ---
    cover = {
        12: "团队名称：啊么队（个人参赛）",
        13: "参赛编号：AIC-2026-____________",
        14: "作品名称：VeriSpec 可验证的测试意图编译器",
        19: "日期：2026 年 11 月",
    }
    for idx, text in cover.items():
        p = paras[idx]
        p.text = ""
        run = p.add_run(text)
        set_run(run, size=Pt(14) if idx in (12, 13, 14) else Pt(12), bold=False)

    # --- 目录：保留标题与分节符，移除示例条目 ---
    for p in paras[21:36]:
        remove(p)
    toc = toc_field(doc)
    paras[36]._element.addprevious(toc._p)

    # --- 作品简介 ---
    for p in paras[38:42]:
        remove(p)
    brief = (
        "3GPP 一致性测试用例依赖工程师从规范中手抄条款、拼装步骤、填写 ASN.1 字段；"
        "规范每次改版都要重核，字段漏填、消息不存在、测试目的未覆盖往往到联调才暴露。"
        "VeriSpec 面向 6G 标准持续演进，把 3GPP 条款编译成结构化测试意图，并为每个结论给出"
        "机器可读的保证范围。模型负责生成与修复；独立校验器检查消息存在性（R1）、字段归属（R2）、"
        "测试目的引用（R3）、首个 NTN 取值语义切片（R4），并新增字段层级（R5）与顺序/依赖（R6）"
        "两类数据驱动约束。结果分为范围内已验证、已证伪和证据不足，"
        "同时列出尚未校验的时序、定时或条件。当前在 TS 38.523-1 §6.7 的 8 个 NR NTN 用例上闭环："
        "结构合法 8/8，注入缺陷 31/31 检出，真实错误集 16/19 检出；三类语义分层样本开发集"
        "12/12 缺陷检出、6 个控制零误报，独立样本集 8/8 缺陷检出、3 个控制零误报。"
        "同一流水线已迁移到 TS 28.105 AI/ML 管理域，用于验证面向 6G 的跨域适配路径。"
    )
    p = body_par(doc, brief, indent=True)
    paras[42]._element.addprevious(p._p)

    # --- 正文：移除模板骨架 ---
    for p in paras[43:71]:
        remove(p)

    # ================= 正文 =================
    heading(doc, "一、产品概述", 1)
    heading(doc, "（一）产品名称", 2)
    body_par(doc, "**VeriSpec 可验证的测试意图编译器**。输入是 3GPP 规范条款，输出是结构化中间表示（IR）"
                  "及其保证范围。系统不把“校验器没有报错”扩展成“整体符合规范”，而是明确记录已经检查、"
                  "已经证伪和仍需人工判断的内容。")
    heading(doc, "（二）项目定位", 2)
    body_par(doc, "一句话：**面向 6G 标准持续演进，把 3GPP 条款编译成可验证的测试意图，并把保证边界随产物一起交付。**")
    body_par(doc, "6G 尚未形成可直接用于一致性测试的完整规范，因此当前选择 Rel-19 NTN 与 AI/ML 管理作为"
                  "6G 前置技术验证场。"
                  "截至 2026 年 10 月，3GPP Rel-20 仍处 Open 状态，首个 6G 规范的功能冻结按公开时间表"
                  "约在 2028 年 12 月。项目不宣称已经覆盖 6G 用例，而是验证未来标准工程需要的条款编译、"
                  "确定性判定、证据追溯和跨域适配机制。当前主切片为 TS 38.523-1 §6.7 的 8 个 NR NTN 用例。")
    body_par(doc, "**6G 冻结后迁移什么**：不是现在的 8 个用例，而是“规范条款 → 可执行测试意图 → "
                  "确定性校验 → 字段级证据”这条流水线。具体接三个方向：NTN 测试、AI 空口测试、"
                  "网络自动化测试；AI 模型性能与射频指标不归本工具判。详见第五节。")
    heading(doc, "（三）目标用户与场景", 2)
    table(doc,
          ["用户", "当前痛点", "本产品的位置"],
          [["卫星终端/模组测试工程师", "用例编写与维护是长期人力成本", "生成初稿，人工只核对字段级差异"],
           ["认证实验室/运营商测试团队", "规范每版更新，回归用例要跟着改", "条款更新 → 受影响用例的影响分析"],
           ["测试工具链团队", "需要可追溯、可复现的判定依据", "导出 JSON 接 CI，做条款更新回归"]],
          widths=[4.6, 5.8, 4.6])
    body_par(doc, "注：以上为行业角色的结构性描述，未指向任何具体厂商；尚未获得客户名称、价格或试点证明。", indent=False, size=Pt(9))

    heading(doc, "（四）和“把条款贴给大模型”的区别", 2)
    body_par(doc, "通用大模型可以写出一段看起来合理的测试步骤，但产物无法被机器判错。VeriSpec 的输出先过"
                  "确定性校验器：不合格就**拒收**，不写入结果；信息不足就**弃权**，不生成 IE 字段内容。"
                  "校验后还会列出未验证内容。评审人员看到的是一份有边界的证据，而不是一个笼统的“通过”。")

    heading(doc, "二、技术方案与实现质量", 1)
    heading(doc, "（一）总体架构", 2)
    picture(doc, os.path.join(FIGDIR, "fig1-pipeline.png"), 15.0,
            "图 1  VeriSpec 链路：单向、无环；校验器只读 IR 与符号表，不调用模型")
    body_par(doc, "链路单向、无环，每一段都可单独替换。三条设计约束写在代码结构里，不是口头承诺：")
    bullet(doc, "**校验器只读 IR，不读自然语言、不调模型**（ADR-0002）。若允许模型参与校验，“自证”就退化为模型自评。")
    bullet(doc, "**输入侧与答案侧物理隔离**：评测时只把 inputs 送进模型，answers 仅用于比对。")
    bullet(doc, "**规范原文不入库**：仓库只放抽取脚本与用例编号，复现者从 ETSI 自行下载后重放（ADR-0003）。")

    heading(doc, "（二）关键机制一：按版式坐标解析规范", 2)
    body_par(doc, "规范不是纯文本。用常规文本抽取时，测试步骤表的方向箭头会大量丢失——实测 8 个用例合计"
                  "只剩 16 个箭头，表格在文本层里是“塌”的。因此步骤表改用 **pdfplumber 按字符坐标重建列**，"
                  "把 St / Procedure / U-S / Message / TP / Verdict 六列还原后逐行结构化。")
    body_par(doc, "这一步还暴露了两类真实工程问题：**规范自身的笔误**——6.7.1.3 的行为表标题被写成"
                  " Table 6.1.7.3.3.2-1，解析器按标题归属用例时必须做归一化；**跨页标题分离**——6.7.1.6 的"
                  "行为表在次页开头、标题留在上一页，且步骤号为 0/0A 而非纯数字，归属规则改为"
                  "“标题 carry + 仅当相邻页只出现一个用例号时承接”。这意味着方法的输入不依赖人工整理，"
                  "换一份规范即可重放。")

    heading(doc, "（三）关键机制二：结构化中间表示（IR）", 2)
    body_par(doc, "生成的产物不是一段文字，而是 IR。IR 的关键设计是把“步骤”与“信令”分层：步骤层可被规则检查，"
                  "信令层可被符号表检查，两层都不需要模型参与判断。tp_ref 字段把每个步骤绑回测试目的条目，"
                  "这是“覆盖检查”能自动化的唯一依据。")
    table(doc,
          ["层", "内容", "谁来校验"],
          [["tp", "测试目的，with/ensure that/when/then 四元组", "确定性解析器（原文即准形式化）"],
           ["steps", "语义层步骤：执行主体、方向、消息", "覆盖检查（每条 then 是否被步骤覆盖）"],
           ["messages", "信令层：消息名、衍生路径、IE 字段与取值", "符号表（消息与字段是否存在）"]],
          widths=[3.2, 6.8, 5.0])

    heading(doc, "（四）关键机制三：确定性校验器（核心）", 2)
    body_par(doc, "校验器不调用模型。当前实现六类确定性检查，其中 R4/R5/R6 是三类可执行语义切片：")
    table(doc,
          ["规则", "检查内容", "判错的后果"],
          [["R1 消息存在", "IR 中的消息名是否在符号表中；非空、非物理层/NAS 的写法一律判", "生成了不存在的消息 → 拒收"],
           ["R2 字段合法", "ies[].name 的叶子名是否属于该消息的 ASN.1 字段（含人工复核的嵌套/别名）", "张冠李戴的 IE → 拒收"],
           ["R3 覆盖完整", "每条测试目的是否被至少一个步骤引用", "测试目的没被验证 → 拒收"],
           ["R4 取值语义", "cellBarredNTN 的缺失、notBarred、barred 是否与 TP 取值和驻留行为一致", "字段合法但语义写反 → 拒收并给出反例"],
           ["R5 字段层级", "字段是否位于规范允许的消息与嵌套路径（如 ue-Identity → PagingRecord）", "字段存在但层级错 → 拒收并给出声明路径/允许路径/反例"],
           ["R6 顺序依赖", "Paging 是否先于 SIB25/SIB4；重选目的是否具备 SIB4 及载频字段", "单条消息都合法但整体流程错 → 拒收或证据不足"]],
          widths=[3.0, 8.0, 4.0])
    body_par(doc, "R5/R6 的规则不写在校验器分支里，而是配置在 tools/rules/*.json；每条规则记录规范条款、"
                  "适用范围和 unverified 边界。新增同类规则只改 JSON，不改主流程。")
    body_par(doc, "符号表来自 TS 38.331 的 ASN.1（半自动抽取字段路径 + 人工筛选），**明确禁止用模型生成符号表**——"
                  "否则校验器自身会错，“确定性”就成了空话。当前符号表覆盖 15 个消息；LTE 条目只保证 R1，"
                  "R2 跳过不完整字段集。")
    body_par(doc, "**校验器自身的质量用真实错误集度量，而不是自我感觉。** 从真实模型输出（产品链路与无辅助基线）"
                  "人工标注 19 条错误，标注在运行前固定；逐条对照 gold IR 与 TS 38.331。结果：")
    table(doc,
          ["口径", "检出", "漏检", "检出率", "范围内 R1/R2/R3", "范围外"],
          [["改动前校验器", "2", "17", "10%", "2/16", "0/3"],
           ["当前校验器", "16", "3", "84%", "**16/16**", "0/3"]],
          widths=[2.8, 2.0, 2.0, 2.0, 4.2, 2.0], font=Pt(8))
    body_par(doc, "原 3 条漏检都属于校验器当时未声明的范围：方向取值（N/A）、步骤顺序（Paging 晚于 SIB25）、"
                  "消息完整性（缺 SIB4）。新增 R6 在事后诊断中额外覆盖后两类（B18/B19），但原标注在 R6 之前固定，"
                  "总检出率仍按 16/19 报，不追认进原口径；B17 的 direction 错误仍未被 R1–R6 覆盖。"
                  "不把范围外漏检混进检出率。改动前 R1 只检查 RRC/SIB/MIB/Paging 前缀，"
                  "漏掉“System Information (...)”“TN NR Cell 10 configured...”“E-UTRA SIB1”“NR SIB1”"
                  "等把说明文字/字段名当消息名的真实错误；改动前 R2 只要字段名在全局 ASN.1 集合里就放过，"
                  "无法发现“字段放错消息”。这两处已在当前版本修正。")
    body_par(doc, "本测试还在**产品自己的真实输出** 6.7.1.5 中查到一条错放字段（distanceThresh-r17 放进 SIB2）；"
                  "已用同一校验器反馈重生成并修正快照。这是“校验器真的会拒收自己”的证据，不是只测模板。")
    heading(doc, "（五）语义变异集与保证范围", 2)
    body_par(doc, "R1–R3 只能发现名称与引用问题。为验证“字段和枚举都合法，但测试结论写反”的高风险错误，"
                  "项目从 6.7.1.3 官方答案构造受控语义变异，不调用模型，不改变其他条件。")
    table(doc,
          ["样本", "变异", "R1–R3", "R4", "结果"],
          [["缺失状态反转", "Not present → notBarred", "通过", "检出", "已证伪"],
           ["可驻留状态反转", "notBarred → barred", "通过", "检出", "已证伪"],
           ["禁止驻留状态反转", "barred → notBarred", "通过", "检出", "已证伪"],
           ["预期行为反转", "TP2 camps → no camping", "通过", "检出", "已证伪"],
           ["官方答案控制样本", "无变异", "通过", "通过", "范围内已验证"],
           ["缺少声明控制样本", "删除第三个取值", "通过", "不猜测", "显示未验证"]],
          widths=[3.0, 4.6, 2.0, 2.0, 3.4], font=Pt(8.5))
    body_par(doc, "结果为 4/4 语义缺陷检出、2 个控制样本零误报。该结果只覆盖 cellBarredNTN 三态语义，"
                  "不能外推为全协议语义正确。产品把完整协议时序与定时约束继续列为未验证。")
    body_par(doc, "R5/R6 使用同一套三态裁决。R5 从 Paging/SIB1/SIB4 三个真实缺陷构造层级样本；"
                  "R6 从 Paging→SIB25/SIB4 顺序与 6.7.1.5/6 异频重选依赖构造样本。")
    table(doc,
          ["规则族", "开发集", "独立样本集", "控制误报"],
          [["R4 取值—行为", "4/4", "3/3", "0"],
           ["R5 字段层级", "4/4", "2/2", "0"],
           ["R6 顺序与依赖", "4/4", "3/3", "0"]],
          widths=[4.2, 3.4, 3.6, 3.0], font=Pt(8.5))
    body_par(doc, "只给叶子名、无法判断层级的输入返回“证据不足”，不猜测；同一 st 内的并行步骤不算顺序冲突。"
                  "独立样本集与开发集同日编写，不是实现前预注册，对外只称“独立样本”。")
    picture(doc, os.path.join(FIGDIR, "fig2-blindset-clean.png"), 12.0,
            "图 2  真实错误集盲测：19 条真实模型错误，改动前 2/19，当前 16/19")
    body_par(doc, "已知边界：R5 只判定声明了路径的 IR，只有叶子名时返回证据不足；R6 只覆盖上述配置切片，"
                  "不代表完整协议时序与定时器语义。", size=Pt(10))

    heading(doc, "（六）评测方法：遮住答案，逐例公示", 2)
    body_par(doc, "首期基准取自 TS 38.523-1 §6.7，共 14 个用例，按过程类型异质取样 8 个。官方答案侧规模："
                  "**59 个步骤、25 张信令表、42 个叶子字段**。指标定义如下；**不报平均数**，因为 8 例无统计意义。")
    table(doc,
          ["指标", "定义", "分母"],
          [["L1 结构合法", "生成物能否解析为 IR，且每个步骤具备主体/方向/消息", "8 例"],
           ["L3 关键 IE 命中", "生成字段对官方叶子字段的 recall（字段名归一后比对）", "7 例（6.7.1.1 原文 None）"],
           ["L2 序列一致性", "与官方“方向+消息”序列的并排对照", "不计分（全库仅 16 个交换）"]],
          widths=[3.0, 8.4, 3.6])
    body_par(doc, "**为什么不报平均分**：n=8（L3 为 7），均值会把 14 个字段的用例与 2 个字段的用例等权，"
                  "制造一个不存在的“总体水平”，并掩盖 0 分样例。故一律呈现逐例矩阵，同时标注该例的答案规模。")
    body_par(doc, "对照实验：系统链路与“裸 prompt”基线使用**同一模型、同一温度、同一输入**，只差流程"
                  "（检索裁剪 / 结构化 IR / 校验器）。基线精确 L3 全 0，不是“什么都没写”，而是字段名不带 -rNN "
                  "版本后缀、或带路径前缀，与 gold 的精确名不同；relaxed 口径去掉路径前缀与 -rNN 后，基线并不弱。"
                  "因此产品优势表述为“ASN.1 精确 + 确定性可校验 + 允许弃权”，而不是“语义猜得更准”。")
    picture(doc, os.path.join(FIGDIR, "fig3-l3-clean.png"), 14.0,
            "图 3  逐例 L3：不报平均数（n=6；6.7.1.1 原文 None，6.7.1.4 弃权）")
    table(doc,
          ["用例", "产品 L3（精确）", "基线 L3（精确）", "基线 L3（relaxed）"],
          [["6.7.1.10", "1.000", "0.000", "0.500"],
           ["6.7.1.12", "0.385", "0.000", "0.417"],
           ["6.7.1.2", "0.333", "0.000", "0.333"],
           ["6.7.1.3", "1.000", "0.000", "1.000"],
           ["6.7.1.4", "弃权", "0.000", "0.000"],
           ["6.7.1.5", "0.667", "0.000", "0.833"],
           ["6.7.1.6", "0.625", "0.000", "0.250"]],
          widths=[2.6, 4.0, 4.0, 4.4], font=Pt(8))

    heading(doc, "（七）实现质量", 2)
    bullet(doc, "**可复现**：提供复现脚本（scripts/），完整流程见附录；评测脚本开源，任何人可用自己的模型跑出可比结果。")
    bullet(doc, "**可替换**：模型调用收敛到单一入口，支持本地代理 / OpenAI 兼容 / Anthropic 官方三种通道，换厂商不改业务代码。")
    bullet(doc, "**可审计**：每次生成记录实际模型名、温度、输入摘要；分数默认标注“遮答案”。")
    bullet(doc, "**失败可见**：失败案例逐条公示，不隐藏低分样例；拒收产物只进 out_rejected/，不覆盖正式结果。")
    body_par(doc, "干净机器验收：克隆后双击 start.bat 即可浏览结果；一条命令 verify_clean.sh 完成 clone → 起服务 → "
                  "页面检查 → gold 0 违规 / 缺陷 31/31 / 真实错误盲测快照断言。前端为 React 构建产物，断网可用。")

    heading(doc, "三、创新点与差异化", 1)
    body_par(doc, "核心创新是**把保证边界作为测试意图的一部分交付**。第一，规范条款被编译为可校验 IR，"
                  "评测时输入与官方答案物理隔离。第二，R1–R6 由独立确定性校验器执行，模型不能修改判定规则。"
                  "第三，每次结果同时列出已检查、冲突反例和未验证维度，避免把局部无报错包装成整体符合规范。"
                  "证据包括注入缺陷 31/31、真实模型错误 16/19，以及三类语义分层样本：开发集 12/12、独立集 8/8、"
                  "控制样本零误报。")
    table(doc,
          ["竞品类别", "能否生成测试意图", "能否自动判错", "能否复现分数", "证据来源"],
          [["① 通用大模型直接 prompt", "是（本作品实测基线）", "否：无校验环节", "部分：本作品可复跑该基线", "本作品实测"],
           ["② RAG 规范问答", "无公开可验证证据", "无公开可验证证据", "无公开可验证证据", "未获取"],
           ["③ 模板/脚本工具", "部分：依赖人工模板填参", "无公开可验证证据", "无公开可验证证据", "未获取"],
           ["④ TTCN-3 测试套件厂商", "否：面向已有套件执行与仿真", "无公开可验证证据", "否：商业套件不开放评测", "未获取"]],
          widths=[3.4, 3.0, 3.0, 3.0, 2.6], font=Pt(8))
    body_par(doc, "注：第 ②–④ 行为基于公开产品定位的推断，未获厂商证实；除第 ① 行外，本作品不掌握可验证的对照数据。",
             indent=False, size=Pt(9))
    body_par(doc, "**知识产权与第三方材料如实披露**：本作品暂无专利或软件著作权。核心代码、校验规则、评测基建与界面由参赛者完成；"
                  "Python、React、Next.js、pdfplumber 等开源组件按各自许可证使用。3GPP/ETSI 规范仅作为公开技术依据，提交包不复制规范原文，"
                  "只提供官方链接、版本号与 SHA256，复现者自行下载。真实性由公开可跑的脚本、基准构建流程与逐例失败记录担保。")
    body_par(doc, "**生成式人工智能使用说明**：本作品在开发与材料整理过程中使用生成式人工智能辅助代码草拟、调试建议、界面原型优化、"
                  "文案润色与测试用例结构化整理。核心技术路线、规则设计、实验方案、数据选择、指标计算和最终表述均由参赛者决定并逐项复核；"
                  "AI 输出不作为真实实验数据、第三方证明或自动判定依据。系统运行时记录实际模型、温度和输入摘要；确定性校验器不调用模型。"
                  "参赛者对全部生成内容、代码和结论承担责任。")

    heading(doc, "四、落地路径与应用前景", 1)
    body_par(doc, "以下为基于规范规模的间接推理，缺乏公开市场数据；涉及“谁在购买、能节省多少”的判断均标 [推断]，"
                  "不作为既定事实引用。")
    heading(doc, "（一）买单的人 [推断]", 2)
    table(doc,
          ["客户类型", "痛点", "本产品的位置"],
          [["测试仪表厂商（TTCN-3 套件供应方）", "用例编写与维护是长期人力成本", "缩短新特性用例的开发周期"],
           ["终端厂商协议测试团队", "规范每版更新，回归用例要跟着改", "规范变更 → 受影响用例的影响分析"],
           ["运营商测试中心/标准研究机构", "需要快速判断新用例覆盖了什么", "用例可读化、覆盖度报告"]],
          widths=[4.6, 5.8, 4.6])
    heading(doc, "（二）实施路径（先做窄的）", 2)
    bullet(doc, "**内部提效工具 [推断]**：面向单一 release、单一过程族，按“节省人天”计价；不给出单条用例人天数字，无公开来源。")
    bullet(doc, "**规范变更影响分析**：每次 release 更新跑一遍，输出“哪些用例受影响、影响在哪一层（消息/字段/步骤）”。这是订阅制形态。")
    bullet(doc, "**测试用例辅助开发平台**：与厂商自有 TTCN-3 工具链对接，成为 IDE/IaaS 插件。")
    heading(doc, "（三）规模推理（不给市场数字）", 2)
    body_par(doc, "公开市场数据未获取，因此只做间接推理：单份测试规范部件 TS 38.523-1 在 v19.6.0 上实测 1181 个用例；"
                  "Rel-15 至 Rel-19 每个 Release 均有新增，Rel-16 变更记录条目达 1355 条（条目数，非用例数）。"
                  "可确定的是，规范每轮 release 均有成批用例新增与修订，凡参与该环节的组织都承担这部分工作量；"
                  "市场空间取决于参与该环节的组织数，该数未获取。")

    heading(doc, "五、面向 6G 标准演进的技术路线", 1)
    body_par(doc, "项目当前在 Rel-19 上验证，因为 6G 一致性测试规范尚未形成。Rel-19 NTN 与 AI/ML 管理分别验证"
                  "空天地融合流程和 AI 原生网络管理流程。两者共享条款编译、测试意图、确定性判定和保证范围，"
                  "用于降低新 Release 与新技术域进入测试体系时的人工重核成本。")
    table(doc,
          ["6G 方向", "3GPP 里的当前对应物", "本作品已有的同构物", "6G 冻结后要补的"],
          [["NTN 测试", "TS 38.523-1 §6.7 NR NTN 空闲态小区选择/重选（当前 8 例）",
            "条款解析 → IR → 步骤/消息/IE → R1–R6 → 保证范围与反例",
            "新 release 的 38.523/38.331 符号表；6G NTN 新流程用例切片"],
           ["AI 空口测试", "Rel-18 AI/ML for NR 研究、Rel-19 CSI/波束/定位的 AI/ML 规范化推进",
            "“测试目的 → 测试意图”的表达层；IE/字段/步骤覆盖的确定性校验",
            "AI/ML 生命周期模板；模型性能本身不在本工具范围"],
           ["网络自动化测试", "NWDAF（TS 23.288）、节能/移动性优化等网络自动化用例",
            "条款 → 意图 → 校验 → 证据的通用骨架；R3 可直接复用",
            "非 ASN.1 符号表适配器（HTTP/JSON schema、策略模型）"]],
          widths=[2.2, 4.2, 4.4, 4.2], font=Pt(8))
    body_par(doc, "为什么不是“蹭赛道”：当前验证的是 5G-Advanced，不是 6G；迁移的是可复用的工程物，不是口号；"
                  "边界写清楚——AI 空口的模型性能、6G 新空口的射频指标，不由本工具判定；本工具只判定“测试意图的结构、"
                  "字段、步骤覆盖是否与规范一致”。")
    body_par(doc, "6G 冻结后的 90 天迁移路线：第 1–2 周从首个 6G 测试规范抽取条款与 ASN.1/IDL 符号表；"
                  "第 3–6 周选 1 个 6G NTN 或 AI 空口用例做穿；第 7–10 周加非 ASN.1 适配器（网络自动化 JSON schema）；"
                  "第 11–13 周与测试团队做小规模评审。判据是“至少 1 个端到端用例 + 至少 1 名测试工程师确认字段级证据可用”。")

    heading(doc, "六、局限与风险", 1)
    table(doc,
          ["局限", "现状", "影响"],
          [["切片窄", "8 个用例、一个过程族", "不能宣称“覆盖 5G 测试”"],
           ["样本量小", "L3 共 42 个叶子字段，单例最低 2 个", "不报均值，只报逐例"],
           ["L2 不可用", "全库仅 16 个消息交换", "序列一致性只作定性展示"],
           ["符号表覆盖有限", "15 个消息；LTE 只做 R1", "未覆盖消息的 R2 跳过，可能漏检"],
           ["语义切片窄", "R5 只判声明路径；R6 只覆盖 Paging/SIB25/SIB4 与 6.7.1.5/6 依赖", "不代表完整协议时序与定时器语义"],
           ["真实错误集仍非第三方", "19 条由作者标注，范围内 16/16；R5/R6 事后诊断另列", "不是独立盲测；范围外 3 条漏检已公示"],
           ["留出集非预注册", "独立样本集与开发集同日编写", "只能称“独立样本”，不能称“预注册留出集”"],
           ["无知识产权", "无专利/软著", "靠可复现性担保"],
           ["未覆盖全链路", "未对接真实 TTCN-3 工具链、未输出 TTCN-3 代码", "距商用产品有明确差距"],
           ["团队规模小", "1 人；兼职投入；外部评审未完成", "迭代速度与背书受限"]],
          widths=[3.6, 6.6, 4.8], font=Pt(8.5))
    body_par(doc, "**风险与应对**：模型能力波动 → 固定记录模型名与温度，按“模型+版本”归档；规范格式变化 → "
                  "解析层与生成层解耦，换语料不改架构；被质疑“只是套壳” → 用校验器的误报数与真实错误集回答，"
                  "而不是用生成的流畅度。")

    heading(doc, "七、附录", 1)
    heading(doc, "（一）复现步骤", 2)
    body_par(doc, "仓库：`scripts/repro.sh` 一键跑通“规范 → 基准 → 生成 → 校验 → 评分”；`scripts/verify_clean.sh` "
                  "完成干净克隆、起服务、页面检查与快照断言。规范 PDF 需从 ETSI 自行下载（ADR-0003，仓库不附带）。", indent=False)
    table(doc,
          ["命令", "作用"],
          [["py -3 tools/validate.py data/gold_ir data/symbols/rrc_symbols.json data/validate/gold.json", "官方答案误报检查（应为 0）"],
           ["py -3 tools/inject.py data/gold_ir data/defects && py -3 tools/validate.py data/defects ...", "缺陷注入与检出（31/31）"],
           ["py -3 tools/blindset.py", "真实错误集盲测（写 results/blindset/）"],
           ["py -3 tools/blindset_new_rules.py", "R5/R6 事后诊断（原 16/19 口径不变，另列额外覆盖）"],
           ["py -3 tools/build_semantic_set.py && py -3 tools/semantic_set_eval.py", "三类语义分族评测（写 results/semantic/report.json）"],
           ["bash scripts/verify_clean.sh", "干净克隆自检（页面 + gold + 缺陷 + 盲测快照）"]],
          widths=[10.5, 4.5], font=Pt(8.5))
    heading(doc, "（二）指标口径与证据清单", 2)
    bullet(doc, "L1 = 8/8；逐例允许空 message；弃权例也计结构合法。")
    bullet(doc, "L3 分母 7 例（6.7.1.1 原文为 None）；衡量字段召回。取值与行为正确性由当前 R4 切片单独衡量。")
    bullet(doc, "缺陷注入 31/31：自建 4 类模板（改名/清 TP/删 TP 步骤/塞假消息）；修正 4 条无效注入后重跑。")
    bullet(doc, "官方答案误报 0/8；真实错误集 16/19，范围内 16/16，范围外 0/3。")
    bullet(doc, "R4 受控语义变异集：4/4 缺陷检出，2 个控制样本零误报；范围仅限 cellBarredNTN 三态语义。")
    bullet(doc, "R5 层级样本：开发集 4/4、独立集 2/2，控制零误报；只判定声明了路径的 IR，叶子名返回证据不足。")
    bullet(doc, "R6 顺序/依赖样本：开发集 4/4、独立集 3/3，控制零误报；仅覆盖 Paging/SIB25/SIB4 与 6.7.1.5/6 依赖切片。")
    bullet(doc, "分族报告不合并总分；insufficient 不计入通过，也不计入误报。")
    bullet(doc, "可复现边界：页面与快照可复现；模型生成需同模型同温度，L3 会波动。")
    heading(doc, "（三）文件索引", 2)
    table(doc,
          ["路径", "内容"],
          [["docs/ARCH.md", "架构与模块边界、接口契约"],
           ["docs/BASELINE.md", "项目基线（范围/交付/不可谈判项）"],
           ["docs/EVAL.md", "指标定义、分母、真实错误集盲测口径"],
           ["docs/6G-RELEVANCE.md", "6G 冻结后迁移对象一页"],
           ["docs/adr/", "决策记录：6G 定位、遮答案评测、规范不重分发、L3 主指标"],
           ["tools/", "解析器、IR 解析、生成、基线、校验、评分、盲测"],
           ["tools/rules/", "R5/R6 数据驱动约束规则（条款、允许路径、未验证边界）"],
           ["docs/DEMO-90S.md", "90 秒收尾演示脚本"],
           ["scripts/", "一键复现、干净克隆验收"]],
          widths=[5.5, 9.5], font=Pt(8.5))
    heading(doc, "（四）真实错误集 19 条（摘要）", 2)
    body_par(doc, "完整逐条见 results/blindset/report.md；下表列出 12 条范围内的代表性样本。", indent=False, size=Pt(9))
    ann_path = os.path.join(ROOT, "data", "blindset", "annotations.json")
    if not os.path.exists(ann_path):
        ann_path = os.path.join(ROOT, "results", "blindset", "annotations.json")
    ann = json.load(open(ann_path, encoding="utf-8"))
    rows = []
    for item in ann["core"]:
        if not item.get("in_scope"):
            continue
        rows.append([item["id"], item["case"], item["location"],
                     item["error"][:42] + ("…" if len(item["error"]) > 42 else ""),
                     item["expect_rule"]])
        if len(rows) >= 12:
            break
    table(doc, ["ID", "用例", "位置", "错误", "规则"], rows,
          widths=[1.0, 2.0, 3.8, 7.0, 1.2], font=Pt(7.5))
    body_par(doc, "注：标注在运行前固定；3 条范围外漏检（方向 N/A、Paging 顺序、缺 SIB4）不在上表。", indent=False, size=Pt(9))
    heading(doc, "（五）团队与协作", 2)
    body_par(doc, "当前 1 人完成产品、评测与文档，按兼职工时投入；工程协作者在招募中，尚未确认。"
                  "计划邀请 1 名测试工程师做 20 分钟评审并给出三句评价，用于补“落地/团队”两项；"
                  "截至提交日未完成，故不作为已获得的外部背书。")

    # --- 元数据 ---
    doc.core_properties.title = "VeriSpec 可验证的测试意图编译器"
    doc.core_properties.subject = "人工智能+6G 青年创新创业大赛·创新产品赛道·技术方案"
    doc.core_properties.author = "啊么队"
    doc.save(DOCX)
    print("wrote", DOCX)

    # --- Word 导出 PDF ---
    try:
        import win32com.client as win32
        word = win32.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        wdoc = word.Documents.Open(DOCX)
        wdoc.Fields.Update()
        for toc in wdoc.TablesOfContents:
            toc.Update()
        wdoc.Repaginate()
        wdoc.SaveAs(PDF, FileFormat=17)  # wdFormatPDF
        pages = wdoc.ComputeStatistics(2)  # wdStatisticPages
        wdoc.Close(False)
        word.Quit()
        print("wrote", PDF, "pages=", pages)
    except Exception as e:
        print("[warn] Word 导出失败：", type(e).__name__, e)
        print("可手动打开 DOCX 另存为 PDF；DOCX 已生成。")


if __name__ == "__main__":
    main()
