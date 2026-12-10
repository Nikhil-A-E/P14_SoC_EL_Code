"""Build submission/P14_SoC_EL_Presentation.pptx from base.pptx (the RVCE sample deck's frame).

Usage: python build_presentation.py <base.pptx> <out.pptx>
base.pptx: title slide, 34 copies of a content slide, closing slide (see make_base.py).
"""
import copy
import os
import sys

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FIG = os.path.join(ROOT, "paper", "figs")

BLUE = RGBColor(0x00, 0x58, 0x93)
CARD1 = RGBColor(0xEA, 0xF1, 0xF8)
CARD2 = RGBColor(0xF3, 0xF5, 0xFB)
WARM = RGBColor(0xFD, 0xF3, 0xE1)
WARM_T = RGBColor(0xB4, 0x5F, 0x06)
GREEN = RGBColor(0xEC, 0xF6, 0xEE)
GREEN_T = RGBColor(0x2E, 0x7D, 0x32)
TEXT = RGBColor(0x1F, 0x29, 0x37)
GREY = RGBColor(0x6B, 0x72, 0x80)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xC9, 0xD6, 0xE3)

X0, W0 = 1.99, 19.10      # content left edge and width (inches), as in the sample
Y0 = 3.50                 # content top


# --------------------------------------------------------------------------- helpers
def strip(slide):
    for sh in list(slide.shapes):
        if not (sh.name.startswith("Google Shape") or sh.name == "Picture 1"):
            sh._element.getparent().remove(sh._element)


def set_text(shape, text):
    tf = shape.text_frame
    p = tf.paragraphs[0]
    if not p.runs:  # slide-number field: keep the field, update its cached text
        for t in p._p.iter(qn("a:t")):
            t.text = text
        return
    r = p.runs[0]
    r.text = text
    for extra in p.runs[1:]:
        extra._r.getparent().remove(extra._r)
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def frame(slide, title, num):
    for sh in slide.shapes:
        if sh.name.endswith(";139;p7"):
            set_text(sh, title)
        elif sh.name.endswith(";143;p7"):
            set_text(sh, str(num))


def _bullet(p, on, level=0):
    pPr = p._p.get_or_add_pPr()
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont"):
        for e in pPr.findall(qn(tag)):
            pPr.remove(e)
    if on:
        pPr.set("marL", str(int(Inches(0.38 + 0.38 * level))))
        pPr.set("indent", str(int(-Inches(0.3))))
        f = etree.SubElement(pPr, qn("a:buFont"))
        f.set("typeface", "Arial")
        c = etree.SubElement(pPr, qn("a:buChar"))
        c.set("char", "•")
    else:
        pPr.set("marL", "0")
        pPr.set("indent", "0")
        etree.SubElement(pPr, qn("a:buNone"))


def text(slide, x, y, w, h, paras, size=26, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font="Calibri", name=None, margin=0.05, spacing=6):
    """paras: list of str or (str, dict) where dict may hold size,bold,color,bullet,italic,level."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, "margin_" + side, Inches(margin))
    first = True
    for item in paras:
        s, o = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = o.get("align", align)
        p.space_after = Pt(o.get("space", spacing))
        _bullet(p, o.get("bullet", False), o.get("level", 0))
        runs = o.get("runs", [(s, {})])
        for rs, ro in runs:
            r = p.add_run()
            r.text = rs
            f = r.font
            f.name = ro.get("font", o.get("font", font))
            f.size = Pt(ro.get("size", o.get("size", size)))
            f.bold = ro.get("bold", o.get("bold", bold))
            f.italic = ro.get("italic", o.get("italic", False))
            f.color.rgb = ro.get("color", o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill=CARD1, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(1.25)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.text_frame.text = ""
    return s


def card(slide, x, y, w, h, head, items, fill=CARD1, head_color=BLUE, size=24, head_size=30, line=LINE):
    box(slide, x, y, w, h, fill, line)
    paras = [(head, {"size": head_size, "bold": True, "color": head_color, "space": 10})]
    for it in items:
        if isinstance(it, tuple):
            paras.append(it)
        else:
            paras.append((it, {"bullet": True, "size": size}))
    text(slide, x + 0.28, y + 0.22, w - 0.56, h - 0.4, paras, size=size)


def banner(slide, y, msg, h=0.82, size=24, x=X0, w=W0):
    b = box(slide, x, y, w, h, BLUE)
    text(slide, x + 0.3, y, w - 0.6, h, [(msg, {"align": PP_ALIGN.CENTER})], size=size, color=WHITE,
         bold=True, anchor=MSO_ANCHOR.MIDDLE)
    return b


def stat(slide, x, y, w, h, value, label, vsize=44, fill=CARD1):
    box(slide, x, y, w, h, fill, LINE)
    text(slide, x, y + 0.15, w, h - 0.3,
         [(value, {"size": vsize, "bold": True, "color": BLUE, "align": PP_ALIGN.CENTER, "space": 2}),
          (label, {"size": 21, "color": GREY, "align": PP_ALIGN.CENTER})],
         anchor=MSO_ANCHOR.MIDDLE)


def num_circle(slide, x, y, n, d=0.8, size=30):
    o = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    o.fill.solid()
    o.fill.fore_color.rgb = BLUE
    o.line.fill.background()
    o.shadow.inherit = False
    tf = o.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(n)
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = WHITE
    r.font.name = "Calibri"


def caption(slide, x, y, w, s, align=PP_ALIGN.CENTER):
    text(slide, x, y, w, 0.5, [(s, {"align": align})], size=20, color=GREY, bold=True)


def table(slide, x, y, w, rows, widths, head_size=21, body_size=19, row_h=0.62, first_col_blue=True,
          mono_cols=()):
    nr, nc = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gf.table
    # plain look like the sample: no banding style
    tblPr = tbl._tbl.tblPr
    for a in ("firstRow", "bandRow"):
        tblPr.set(a, "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is not None:
        tblPr.remove(sid)
    tot = sum(widths)
    for i, cw in enumerate(widths):
        tbl.columns[i].width = Inches(w * cw / tot)
    for ri, row in enumerate(rows):
        tbl.rows[ri].height = Inches(row_h)
        for ci, val in enumerate(row):
            c = tbl.cell(ri, ci)
            c.margin_left = c.margin_right = Inches(0.1)
            c.margin_top = c.margin_bottom = Inches(0.05)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if ri == 0 else (WHITE if ri % 2 else CARD2)
            tf = c.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            r = p.add_run()
            r.text = str(val)
            f = r.font
            f.name = "Courier New" if (ri > 0 and ci in mono_cols) else "Calibri"
            if ri == 0:
                f.size, f.bold, f.color.rgb = Pt(head_size), True, WHITE
            else:
                f.size = Pt(body_size)
                f.bold = (ci == 0 and first_col_blue)
                f.color.rgb = BLUE if (ci == 0 and first_col_blue) else TEXT
            # thin cell borders
            tcPr = c._tc.get_or_add_tcPr()
            for edge in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                ln = etree.SubElement(tcPr, qn(edge))
                ln.set("w", "9525")
                sf = etree.SubElement(ln, qn("a:solidFill"))
                clr = etree.SubElement(sf, qn("a:srgbClr"))
                clr.set("val", "C9D6E3")
            # schema order: borders must precede the fill
            fill_el = tcPr.find(qn("a:solidFill"))
            if fill_el is not None:
                tcPr.remove(fill_el)
                tcPr.append(fill_el)
    return gf


def picture(slide, path, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y), **kw)
    return pic


def style_chart(ch, size=16):
    ch.font.size = Pt(size)
    ch.font.name = "Calibri"
    ch.font.color.rgb = TEXT


# --------------------------------------------------------------------------- flowchart
def _flow_node(slide, x, y, w, h, title, sub, fill=CARD1, shape=MSO_SHAPE.ROUNDED_RECTANGLE, tcolor=BLUE,
               scolor=TEXT, line=BLUE):
    s = box(slide, x, y, w, h, fill, line, shape=shape, radius=0.12)
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, "margin_" + side, Inches(0.08))
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = title
    r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(22), True, tcolor, "Calibri"
    if sub:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = sub
        r2.font.size, r2.font.color.rgb, r2.font.name = Pt(17), scolor, "Calibri"
    return s


def _arrow(slide, a, a_site, b, b_site, elbow=False):
    from pptx.enum.shapes import MSO_CONNECTOR
    c = slide.shapes.add_connector(MSO_CONNECTOR.ELBOW if elbow else MSO_CONNECTOR.STRAIGHT, 0, 0, 0, 0)
    c.begin_connect(a, a_site)
    c.end_connect(b, b_site)
    c.line.color.rgb = BLUE
    c.line.width = Pt(2.25)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def methodology_slide(s):
    """Design and verification flow as an editable flowchart (rectangle sites: 0 top, 1 left, 2 bottom, 3 right)."""
    cols, gap, bw, bh = 5, 0.72, 3.2, 1.75
    xs = [X0 + i * (bw + gap) for i in range(cols)]
    y1, y2 = 3.45, 7.15
    row1 = [("1. Specification", "40-instruction RV32I subset, memory map, halt rules"),
            ("2. RTL design", "SystemVerilog core, SoC and self-check monitor"),
            ("3. Unit testbenches", "ALU, register file, decoder vs. reference models"),
            ("4. Assembly test programs", "directed, error, application, random"),
            ("5. Assemble and load", "rvasm.py to hex, $readmemh into IMEM/DMEM")]
    n1 = [_flow_node(s, xs[i], y1, bw, bh, t, d, CARD1 if i % 2 == 0 else CARD2) for i, (t, d) in enumerate(row1)]
    for i in range(cols - 1):
        _arrow(s, n1[i], 3, n1[i + 1], 1)

    # row 2 runs right to left
    run = _flow_node(s, xs[4], y2, bw, bh, "6. Run both models", "golden ISS (Python) and RTL in Vivado xsim", CARD2)
    dia = _flow_node(s, xs[3] - 0.15, y2 - 0.35, bw + 0.3, bh + 0.7, "Trace and state match?", None, WHITE,
                     shape=MSO_SHAPE.DIAMOND)
    met = _flow_node(s, xs[2], y2, bw, bh, "7. Pass rate and coverage", "30 / 30 programs, 40 / 40 instructions", CARD1)
    fi = _flow_node(s, xs[1], y2, bw, bh, "8. Fault injection", "1024 stuck-at faults, signature vs. software", CARD2)
    syn = _flow_node(s, xs[0], y2, bw, bh, "9. Synthesis and timing", "Vivado, Artix-7: area, Fmax, with/without monitor", CARD1)
    _arrow(s, n1[4], 2, run, 0)
    _arrow(s, run, 1, dia, 3)
    _arrow(s, dia, 1, met, 3)
    _arrow(s, met, 1, fi, 3)
    _arrow(s, fi, 1, syn, 3)
    # "no" loop: diamond top -> up to mid-gap -> left -> up into RTL design bottom
    dx, dy = xs[3] + bw / 2, y2 - 0.35
    rx, ry = xs[1] + bw / 2, y1 + bh
    my = (ry + dy) / 2 + 0.15
    ff = s.shapes.build_freeform(Inches(dx), Inches(dy), scale=1.0)
    ff.add_line_segments([(Inches(dx), Inches(my)), (Inches(rx), Inches(my)), (Inches(rx), Inches(ry))],
                         close=False)
    loop = ff.convert_to_shape()
    loop.fill.background()
    loop.line.color.rgb = WARM_T
    loop.line.width = Pt(2.25)
    loop.shadow.inherit = False
    tail = etree.SubElement(loop.line._get_or_add_ln(), qn("a:tailEnd"))
    tail.set("type", "triangle")
    text(s, rx + 0.25, my - 0.55, 6.0, 0.5, [("No: fix the RTL or the test, then re-run", {"italic": True})],
         size=19, color=WARM_T, bold=True)
    text(s, xs[2] + bw + 0.02, y2 + bh / 2 - 0.55, 0.75, 0.45, ["Yes"], size=19, color=GREEN_T, bold=True)
    banner(s, 10.1, "Every program must match the golden model instruction by instruction before the metrics, "
                    "fault study and synthesis are run.", h=1.0, size=22)


# --------------------------------------------------------------------------- slides
def build(base, out):
    prs = Presentation(base)
    S = list(prs.slides)
    title_slide, content, closing = S[0], S[1:-1], S[-1]
    for s in content:
        strip(s)
    it = iter(content)
    n = [1]

    def nxt(title):
        s = next(it)
        n[0] += 1
        frame(s, title, n[0])
        return s

    # ---- 1. title
    for sh in title_slide.shapes:
        nm = sh.name
        if nm.endswith(";36;p1"):
            set_text(sh, "SCRV: RTL Design and Simulation of a Self-Checking RISC-V Instruction Subset Processor")
        elif nm.endswith(";42;p1"):
            set_text(sh, "Experiential Learning Presentation: Project P14")
        elif nm.endswith(";43;p1"):
            tf = sh.text_frame
            ps = tf.paragraphs
            r0 = ps[0].runs[0]
            r0.text = "Course: System on Chip Design (EC374TFD)"
            for extra in ps[0].runs[1:]:
                extra._r.getparent().remove(extra._r)
            if len(ps) > 1:
                ps[1].runs[0].text = "Nikhil A E (1RV23EC089)  |  Poornachandra B R (1RV23EC095)  |  Manaswi (1RV23EC075)"
                for extra in ps[1].runs[1:]:
                    extra._r.getparent().remove(extra._r)
        elif nm.endswith(";44;p1"):
            lines = ["Guide Name: Dr. Sowmya K B", "Designation: Assistant Professor",
                     "Department of Electronics and Communication Engineering"]
            for p, line in zip(sh.text_frame.paragraphs, lines):
                p.runs[0].text = line
                for extra in p.runs[1:]:
                    extra._r.getparent().remove(extra._r)

    # ---- 2. outline
    s = nxt("Outline")
    items = ["Introduction and project overview",
             "Literature survey of simple RISC-V cores and self-test work",
             "Research gap, problem statement and objectives",
             "Instruction subset, datapath and control architecture",
             "Core datapath units, self-check monitor and memory integration",
             "Verification: unit testbenches, directed tests and RISC-V assembly programs",
             "Results: pass rate, coverage, waveforms, area, timing and fault detection",
             "Course outcomes, conclusion and future scope"]
    for i, t in enumerate(items):
        yy = Y0 - 0.2 + i * 0.95
        num_circle(s, X0, yy, i + 1, d=0.68, size=24)
        text(s, X0 + 0.95, yy - 0.02, 17.5, 0.72, [t], size=28, anchor=MSO_ANCHOR.MIDDLE)

    # ---- 3. introduction
    s = nxt("Introduction")
    w = (W0 - 0.8) / 3
    card(s, X0, Y0, w, 7.66, "RISC-V in SoCs", [
        "Open ISA from RISC-V International: no licence fee to implement it",
        "Small base integer set (RV32I) with optional extensions M, A, F, D, C",
        "An SoC can pick the smallest core that fits, e.g. a controller next to an accelerator",
        "Standard GNU and LLVM toolchains"], CARD1, size=27, head_size=33)
    card(s, X0 + w + 0.4, Y0, w, 7.66, "What is SCRV?", [
        "Self-Checking RISC-V: a single-cycle core for 40 RV32I instructions",
        "Written in SystemVerilog, simulated in Vivado xsim",
        "Integrated with 4 KB instruction and 4 KB data memory",
        "One instruction per clock (CPI = 1)"], CARD2, size=27, head_size=33)
    card(s, X0 + 2 * (w + 0.4), Y0, w, 7.66, "Key features", [
        "Shared adder-subtractor and shared shifter in the ALU",
        "On-chip monitor: 32-bit retirement signature and 40-bit coverage bitmap",
        "Golden instruction-set simulator checks every retired instruction",
        "755 LUTs, 53.9 MHz on Artix-7"], CARD1, size=27, head_size=33)

    # ---- 4. overview
    s = nxt("Project Overview")
    banner(s, Y0, "SCRV: a single-cycle RV32I-subset core with an on-chip self-check monitor, verified instruction by "
                  "instruction against a golden model and synthesised for Artix-7.", h=1.6, size=28)
    vals = [("30 / 30", "programs pass"), ("40 / 40", "instructions covered"),
            ("755 LUTs", "core, no monitor"), ("53.9 MHz", "post-route Fmax")]
    sw = (W0 - 3 * 0.3) / 4
    for i, (v, l) in enumerate(vals):
        stat(s, X0 + i * (sw + 0.3), 5.45, sw, 1.9, v, l)
    hw = (W0 - 0.5) / 2
    card(s, X0, 7.7, hw, 3.2, "What was built", [
        "RTL core, SoC wrapper and self-check monitor (SystemVerilog)",
        "Python assembler, golden simulator and regression runner"], CARD1, size=24, head_size=28)
    card(s, X0 + hw + 0.5, 7.7, hw, 3.2, "What was evaluated", [
        "Pass rate, instruction coverage, area and timing",
        "1024-fault injection study: signature vs. software checks"], CARD2, size=24, head_size=28)

    # ---- 5. literature 1
    s = nxt("Literature Survey (1/2): Simple RISC-V Cores")
    caption(s, X0, 3.3, W0, "Table 1: Small open-source RV32 cores, figures as published by each project (Xilinx 7-series)")
    table(s, X0, 3.85, W0, [
        ["Core", "ISA", "Microarchitecture", "Published size / speed", "Gap for this project"],
        ["PicoRV32 (YosysHQ)", "RV32E/I/IM/IMC", "Multi-cycle, average CPI about 4", "750-2000 LUTs, 250-450 MHz", "No built-in self-check"],
        ["SERV (O. Kindgren)", "RV32I (+M, C, Zicsr)", "Bit-serial", "125 LUTs, 164 FFs (Artix-7)", "Very slow; no coverage"],
        ["DarkRISCV", "RV32I, RV32E", "2- or 3-stage pipeline, no interlocks", "850-1500 LUTs (core)", "No built-in self-check"],
        ["VexRiscv (SpinalHDL)", "RV32I[M][A][F[D]][C]", "2 to 5+ stage pipeline", "504 LUTs, 505 FFs, 243 MHz", "No built-in self-check"],
        ["Ibex (lowRISC)", "RV32I/E + M, C, B", "Small in-order pipeline", "16.85-32.48 kGE (ASIC)", "No built-in self-check"],
        ["BRISC-V (Bandara, FPGA 2019)", "RV32I", "Single-cycle to multi-core", "Design-space exploration tool", "No verification metrics"],
    ], [4.3, 3.6, 4.2, 4.2, 3.4], row_h=0.98, body_size=20)

    # ---- 6. literature 2
    s = nxt("Literature Survey (2/2): Verification and Self-Test")
    caption(s, X0, 3.3, W0, "Table 2: Processor verification, self-test and fault-tolerance studies")
    table(s, X0, 3.85, W0, [
        ["Paper", "Authors, year, venue", "Key takeaway", "Merit", "Demerit"],
        ["TheHuzz", "R. Kande et al., 2022, USENIX Security", "Coverage-driven instruction fuzzing against a golden model", "Found 11 bugs in 4 processors", "Coverage only in simulation"],
        ["Lyra", "J. Huo et al., 2025, arXiv", "FPGA differential testing with hardware coverage", "Fast, on real hardware", "Coverage sits in the test harness, not the core"],
        ["SBST generation for RISC-V", "E. Kaja et al., 2024, IEEE DFT", "Formal + fault simulation produce self-test programs", "Above 91% fault coverage", "Programs generated per core"],
        ["Hybrid in-field testing", "S. Mulhem et al., 2024, arXiv", "Signature compaction for in-field SoC test", "Hides test structure", "Aliasing is the cost"],
        ["Trikarenos", "M. Rogenmoser, L. Benini, 2023, IEEE ICECS", "Three Ibex cores in lockstep with ECC memory", "Strong fault tolerance", "About 3x core logic"],
    ], [3.4, 4.2, 4.6, 3.4, 4.0], row_h=1.12, body_size=20)

    # ---- 7. gap and novelty
    s = nxt("Research Gap and Novelty")
    hw = (W0 - 0.5) / 2
    card(s, X0, Y0, hw, 7.5, "Research gap", [
        "Small course cores are checked only in simulation",
        "Coverage counters live in testbenches or FPGA test harnesses",
        "Self-test needs per-core test programs (SBST)",
        "Fault tolerance by replication triples the area",
        "No small core reports its own correctness and coverage"], WARM, WARM_T, size=28, head_size=34)
    card(s, X0 + hw + 0.5, Y0, hw, 7.5, "Novelty in SCRV", [
        "32-bit MISR signature over every retired instruction (PC, encoding, result, store)",
        "40-bit hardware instruction-coverage bitmap with popcount",
        "Both memory-mapped, so a program can check itself",
        "Removable with MON_EN = 0 to measure exact cost",
        "Cost: +244 LUTs, +104 FFs, -2.6 MHz"], GREEN, GREEN_T, size=28, head_size=34)

    # ---- 8. problem statement
    s = nxt("Problem Statement")
    box(s, X0, Y0, W0, 2.5, BLUE)
    text(s, X0 + 0.35, Y0 + 0.2, W0 - 0.7, 2.2, [
        ("The problem", {"size": 30, "bold": True, "color": WHITE, "space": 8}),
        ("Design and simulate a simple processor for a RISC-V instruction subset (arithmetic, logical, load and store), "
         "verify it with directed testbenches, and report simulation pass rate, supported-instruction coverage and a "
         "synthesis area and timing estimate.", {"size": 25, "color": WHITE})])
    hw = (W0 - 0.5) / 2
    card(s, X0, 6.35, hw, 4.75, "The need", [
        ("A core that is small enough to read and verify completely, yet runs real programs with loops, calls and "
         "memory, so every SoC front-end step can be exercised on it.", {"size": 27})], CARD1)
    card(s, X0 + hw + 0.5, 6.35, hw, 4.75, "Design targets", [
        "100% pass rate on all tests",
        "All supported instructions exercised",
        "Under 1000 LUTs for the core on Artix-7",
        "Monitor cost measured, not estimated"], CARD2, size=27)

    # ---- 9. objectives
    s = nxt("Objectives")
    objs = ["Design a single-cycle SystemVerilog core for a 40-instruction RV32I subset",
            "Integrate instruction memory, data memory and register file into a small SoC",
            "Verify each instruction class with directed testbenches and assembly programs",
            "Measure instruction coverage, aiming at all 40 instructions",
            "Estimate area and Fmax on Artix-7 with Vivado",
            "Add an on-chip self-check monitor and measure its cost and fault detection"]
    cw, ch = (W0 - 0.5) / 2, 2.25
    for i, o in enumerate(objs):
        cx = X0 + (i % 2) * (cw + 0.5)
        cy = Y0 + (i // 2) * (ch + 0.3)
        box(s, cx, cy, cw, ch, CARD1, LINE)
        num_circle(s, cx + 0.28, cy + 0.28, i + 1)
        text(s, cx + 1.35, cy + 0.2, cw - 1.6, ch - 0.4, [o], size=26, anchor=MSO_ANCHOR.MIDDLE)

    # ---- 10. methodology flowchart
    methodology_slide(nxt("Methodology"))

    # ---- 11. instruction subset
    s = nxt("Selected Instruction Subset (40 Instructions)")
    caption(s, X0, 3.3, 11.6, "Table 3: Supported instructions by class", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 11.6, [
        ["Class", "Instructions", "Format"],
        ["Arithmetic", "add sub addi lui auipc", "R, I, U"],
        ["Logical", "and or xor andi ori xori", "R, I"],
        ["Shift", "sll srl sra slli srli srai", "R, I"],
        ["Compare", "slt sltu slti sltiu", "R, I"],
        ["Load", "lb lh lw lbu lhu", "I"],
        ["Store", "sb sh sw", "S"],
        ["Branch", "beq bne blt bge bltu bgeu", "B"],
        ["Jump", "jal jalr", "J, I"],
        ["System", "fence (no-op), ecall, ebreak (halt)", "I"],
    ], [2.6, 6.8, 1.6], row_h=0.72, body_size=21, mono_cols=(1,))
    card(s, 14.1, Y0, 6.99, 7.6, "Why beyond the brief?", [
        "Arithmetic, logic and load/store alone cannot loop or call a subroutine",
        "Branches and jumps let programs check themselves",
        "Covers all of RV32I except CSRs and FENCE.I",
        ("No traps", {"size": 28, "bold": True, "color": BLUE, "space": 8}),
        "Illegal or misaligned operation: core halts with a cause code, no side effects",
        "ECALL / EBREAK retire, then halt"], CARD2, size=23, head_size=28)

    # ---- 12. datapath
    s = nxt("Datapath Architecture")
    picture(s, os.path.join(FIG, "block_diagram.png"), X0, Y0 - 0.1, w=12.6)
    caption(s, X0, 10.75, 12.6, "Fig. 1: SCRV single-cycle datapath; shaded blocks are the SoC memories")
    card(s, 15.0, Y0, 6.09, 7.6, "One instruction per clock", [
        "PC addresses IMEM",
        "Decoder splits fields and builds the immediate",
        "Register file gives two operands",
        "ALU computes result or address",
        "DMEM read or write with byte strobes",
        "Write-back: ALU, load data or PC+4",
        "Next PC: PC+4, PC+imm or (rs1+imm) & ~1"], CARD1, size=22, head_size=28)

    # ---- 13. control
    s = nxt("Control Unit")
    caption(s, X0, 3.3, 13.0, "Table 4: Main control signals per instruction class", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 13.0, [
        ["Class", "ALU A", "ALU B", "ALU op", "RF we", "WB src", "Next PC"],
        ["R-type", "rs1", "rs2", "funct", "1", "ALU", "PC+4"],
        ["I-type ALU", "rs1", "imm", "funct", "1", "ALU", "PC+4"],
        ["LUI", "0", "imm", "ADD", "1", "ALU", "PC+4"],
        ["AUIPC", "PC", "imm", "ADD", "1", "ALU", "PC+4"],
        ["Load", "rs1", "imm", "ADD", "1", "load", "PC+4"],
        ["Store", "rs1", "imm", "ADD", "0", "-", "PC+4"],
        ["Branch", "rs1", "rs2", "SUB", "0", "-", "PC+imm if taken"],
        ["JAL", "-", "-", "-", "1", "PC+4", "PC+imm"],
        ["JALR", "rs1", "imm", "ADD", "1", "PC+4", "ALU & ~1"],
        ["ECALL/EBREAK", "-", "-", "-", "0", "-", "halt"],
    ], [2.8, 1.4, 1.4, 1.6, 1.3, 1.6, 2.9], row_h=0.64, body_size=20)
    card(s, 15.4, Y0, 5.69, 7.5, "Decoder", [
        "Purely combinational",
        "Checks opcode, funct3 and funct7 of every encoding",
        "Anything else raises illegal",
        "Builds I, S, B, U, J immediates",
        "Emits a 6-bit instruction ID for coverage",
        "101 LUTs"], CARD2, size=25, head_size=30)

    # ---- 14. core units
    s = nxt("Core Datapath Units (Custom Hardware)")
    units = [("ALU", "269 LUTs", ["10 operations", "One 33-bit adder for ADD, SUB, SLT, SLTU and branch flags",
                                  "One right shifter; SLL by bit reversal"]),
             ("Register file", "113 LUTs", ["32 x 32 bit, 2 read + 1 write port", "x0 hard-wired to zero",
                                            "Maps to RAM32M (48 LUT-RAM)"]),
             ("Decoder + control", "101 LUTs", ["Full encoding check", "Immediate generator", "Control signals and ID"]),
             ("Load/store + next PC", "in core glue", ["Byte strobes and data replication", "Align and sign/zero extend",
                                                       "Alignment check, monitor address decode"])]
    sw4 = (W0 - 3 * 0.3) / 4
    for i, (h, v, b) in enumerate(units):
        cx = X0 + i * (sw4 + 0.3)
        box(s, cx, Y0, sw4, 6.6, CARD1 if i % 2 == 0 else CARD2, LINE)
        text(s, cx + 0.25, Y0 + 0.2, sw4 - 0.5, 6.2,
             [(h, {"size": 28, "bold": True, "color": BLUE, "space": 2}),
              (v, {"size": 22, "bold": True, "color": GREY, "space": 12})] +
             [(t, {"bullet": True, "size": 22}) for t in b])
    banner(s, 10.35, "Area-aware sharing keeps the whole core at 755 LUTs and 35 flip-flops, with no DSP or block RAM.")

    # ---- 15. monitor
    s = nxt("Self-Check Monitor (Novel Factor)")
    hw = (W0 - 0.5) / 2
    box(s, X0, Y0, hw, 7.6, CARD1, LINE)
    text(s, X0 + 0.3, Y0 + 0.2, hw - 0.6, 7.2, [
        ("Retirement signature unit", {"size": 30, "bold": True, "color": BLUE, "space": 10}),
        ("32-bit MISR, polynomial x^32 + x^22 + x^2 + x + 1", {"bullet": True}),
        ("On every retired instruction it folds in:", {"bullet": True, "space": 4}),
        ("d = instr ^ rotl16(pc) ^ (rd value) ^ (store addr ^ rotl8(data))", {"font": "Courier New", "size": 19, "space": 4}),
        ("S' = {S[30:0], S31^S21^S1^S0} ^ d", {"font": "Courier New", "size": 19, "space": 10}),
        ("One word checks the whole execution; aliasing about 2^-32", {"bullet": True}),
        ("A sw to MON_SIG re-seeds it", {"bullet": True}),
    ], size=23)
    card(s, X0 + hw + 0.5, Y0, hw, 4.6, "Instruction coverage monitor", [
        "40-bit bitmap, one bit per instruction",
        "Retired-instruction counter",
        "Hardware popcount of the bitmap",
        "Coverage is measured by the chip itself"], CARD2, size=25)
    caption(s, X0 + hw + 0.5, 8.35, hw, "Monitor registers at 0xFFFF_FF00 to 0xFFFF_FF14", align=PP_ALIGN.LEFT)
    stat(s, X0 + hw + 0.5, 8.85, (hw - 0.3) / 2, 2.25, "+244", "LUTs (+32%)", vsize=40)
    stat(s, X0 + hw + 0.5 + (hw - 0.3) / 2 + 0.3, 8.85, (hw - 0.3) / 2, 2.25, "+104", "flip-flops", vsize=40)

    # ---- 16. integration
    s = nxt("Integration of Memories and Register File")
    caption(s, X0, 3.3, 10.6, "Table 5: SCRV memory map", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 10.6, [
        ["Address", "Region"],
        ["0x0000_0000-0FFF", "IMEM, 4 KB (instruction port)"],
        ["0x0001_0000-0FFF", "DMEM, 4 KB, byte strobes"],
        ["0xFFFF_FF00", "MON_SIG: signature"],
        ["0xFFFF_FF04", "MON_INSTRET: retired count"],
        ["0xFFFF_FF08 / 0C", "MON_COV_LO / HI: bitmap"],
        ["0xFFFF_FF10", "MON_COV_CNT: {40, popcount}"],
        ["0xFFFF_FF14", "MON_ID: 0x53435256 (\"SCRV\")"],
        ["0xFFFF_FFF0", "TOHOST: test verdict"],
    ], [4.6, 6.0], row_h=0.74, body_size=20, mono_cols=(0,))
    card(s, 13.1, Y0, 7.99, 7.6, "scrv_soc.sv", [
        "Core + 4 KB IMEM + 4 KB DMEM, distributed RAM, asynchronous read",
        "Register file sits inside the core between decoder and ALU",
        "Extra IMEM write port (imem_we) for loading a program at run time",
        "Store to TOHOST raises tohost_valid: pass = 1, fail = (n<<1)|1",
        "Harvard ports, so fetch and data access happen in the same cycle"], CARD2, size=25)

    # ---- 17. verification flow
    s = nxt("Verification Methodology")
    picture(s, os.path.join(FIG, "flow.png"), X0 + 0.4, 3.25, h=7.45)
    caption(s, X0, 10.75, 8.6, "Fig. 2: Design and verification flow")
    lay = [("1  Unit testbenches", "ALU, register file and decoder, each against its own SystemVerilog reference model"),
           ("2  Self-checking programs", "RISC-V assembly per instruction class, error cases and applications"),
           ("3  Golden-model comparison", "Python ISS written from the ISA manual; every retired instruction compared field by field, plus final registers, memory, signature and coverage")]
    for i, (h, b) in enumerate(lay):
        cy = Y0 + i * 2.55
        box(s, 11.0, cy, 10.09, 2.3, CARD1 if i % 2 == 0 else CARD2, LINE)
        text(s, 11.3, cy + 0.15, 9.5, 2.0, [(h, {"size": 27, "bold": True, "color": BLUE, "space": 6}), (b, {"size": 22})])

    # ---- 18. directed testbenches
    s = nxt("Directed Testbenches per Instruction Class")
    caption(s, X0, 3.3, 11.8, "Table 6: Directed test programs", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 11.8, [
        ["Program", "What it checks", "Retired"],
        ["t01_lui_auipc", "U-type instructions", "55"],
        ["t02_alu_reg", "All 10 R-type operations", "581"],
        ["t03_alu_imm", "All 9 OP-IMM operations", "410"],
        ["t04_branch", "6 branches, signed/unsigned limits", "278"],
        ["t05_jal_jalr", "Link values, JALR bit-0 clearing", "98"],
        ["t06_load", "5 loads, every byte lane, extension", "238"],
        ["t07_store", "3 stores, strobes, partial writes", "151"],
        ["t08_misc", "x0, FENCE, all GPRs, RAW chains", "156"],
        ["t09_monitor", "Monitor registers from software", "109"],
        ["e01-e07", "Illegal, CSR, misaligned, ECALL, EBREAK", "1-4 each"],
    ], [3.4, 6.6, 1.8], row_h=0.66, body_size=20)
    caption(s, 14.4, 3.3, 6.69, "Unit testbench checks", align=PP_ALIGN.LEFT)
    stat(s, 14.4, 3.85, 6.69, 1.95, "3080", "tb_alu: 16 corner operands x 10 ops, shift sweep, flags", vsize=40)
    stat(s, 14.4, 6.05, 6.69, 1.95, "191", "tb_regfile: x0, 31 registers on both ports, timing", vsize=40, fill=CARD2)
    stat(s, 14.4, 8.25, 6.69, 1.95, "207", "tb_decoder: 40 encodings + 24 illegal ones", vsize=40)

    # ---- 19. assembly programs
    s = nxt("Test Programs in RISC-V Assembly")
    box(s, X0, Y0, 9.3, 7.15, RGBColor(0x1E, 0x29, 0x3B))
    code = ["crc32:  li   t0, -1         # crc = 0xFFFFFFFF",
            "        li   t3, 0xEDB88320",
            "crc_byte:",
            "        lbu  t1, 0(a0)",
            "        xor  t0, t0, t1",
            "        li   t2, 8",
            "crc_bit:",
            "        andi t4, t0, 1",
            "        srli t0, t0, 1",
            "        beqz t4, crc_nox",
            "        xor  t0, t0, t3",
            "crc_nox:",
            "        addi t2, t2, -1",
            "        bnez t2, crc_bit",
            "        addi a0, a0, 1",
            "        addi a1, a1, -1",
            "        bnez a1, crc_byte",
            "        not  a0, t0",
            "        ret"]
    text(s, X0 + 0.3, Y0 + 0.2, 8.8, 7.2, [(c, {"space": 0}) for c in code], size=17, color=RGBColor(0xE2, 0xE8, 0xF0),
         font="Courier New")
    caption(s, X0, 10.75, 9.3, "a04_crc32.S: CRC-32 of \"123456789\" must equal 0xCBF43926")
    steps = [("Write", "20 programs in sw/tests/*.S with riscv-tests style macros (TEST_RR_OP, TEST_IMM_OP)"),
             ("Assemble", "tools/rvasm.py (own two-pass assembler): .S to IMEM and DMEM hex images; no GCC needed"),
             ("Load", "tb_soc reads the images into IMEM and DMEM with $readmemh, then releases reset"),
             ("Check", "Program writes TOHOST; regression compares RTL trace with the golden ISS")]
    for i, (h, b) in enumerate(steps):
        cy = Y0 + i * 1.95
        num_circle(s, 11.8, cy + 0.15, i + 1)
        text(s, 12.85, cy, 8.24, 1.85, [(h, {"size": 26, "bold": True, "color": BLUE, "space": 2}), (b, {"size": 22})])

    # ---- 20. tools
    s = nxt("Implementation Setup and Tools Used")
    caption(s, X0, 3.3, 12.0, "Table 7: Software tools (no FPGA board or instruments used)", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 12.0, [
        ["Tool", "Version", "Used for"],
        ["AMD Vivado xvlog / xelab / xsim", "2025.2", "Compile and simulate RTL and testbenches"],
        ["AMD Vivado synthesis + implementation", "2025.2", "Area, timing, power on xc7a35tcpg236-1"],
        ["SystemVerilog (IEEE 1800)", "-", "RTL and testbenches"],
        ["Python", "3.10.11", "Assembler, golden ISS, random tests, regression"],
        ["matplotlib", "3.10.8", "Waveform figures from VCD"],
        ["MiKTeX pdfLaTeX", "25.12", "Paper (IEEE Access template)"],
    ], [4.6, 1.6, 5.8], row_h=0.92, body_size=20)
    card(s, 14.5, Y0, 6.59, 7.6, "Simulation setup", [
        "10 ns clock in the testbench",
        "30 programs: 9 directed, 7 error, 4 application, 10 random",
        "Random programs: fixed seeds 1001-1010",
        "One command runs all: python tools/run_regression.py",
        "Fault study: --fi adds 1024 runs"], CARD2, size=26)

    # ---- 21. results pass rate / coverage
    s = nxt("Results: Pass Rate and Instruction Coverage")
    vals = [("100%", "3478 / 3478 unit checks"), ("100%", "30 / 30 programs"),
            ("9656", "instructions compared"), ("40 / 40", "instructions covered")]
    sw4 = (W0 - 3 * 0.3) / 4
    for i, (v, l) in enumerate(vals):
        stat(s, X0 + i * (sw4 + 0.3), 3.3, sw4, 1.75, v, l, vsize=40)
    names = ["lui", "auipc", "jal", "jalr", "beq", "bne", "blt", "bge", "bltu", "bgeu", "lb", "lh", "lw", "lbu", "lhu",
             "sb", "sh", "sw", "addi", "slti", "sltiu", "xori", "ori", "andi", "slli", "srli", "srai", "add", "sub",
             "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and", "fence", "ecall", "ebreak"]
    cnt = [795, 67, 175, 139, 297, 836, 117, 187, 153, 78, 82, 81, 479, 114, 87, 123, 122, 303, 2500, 82, 74, 95, 120,
           300, 353, 361, 101, 274, 129, 106, 126, 105, 175, 105, 96, 161, 126, 30, 1, 1]
    cd = CategoryChartData()
    cd.categories = names
    cd.add_series("Times retired", cnt)
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(X0), Inches(5.3), Inches(W0), Inches(5.3), cd)
    ch = gf.chart
    style_chart(ch, 14)
    ch.has_legend = False
    ch.has_title = True
    ch.chart_title.text_frame.text = "Times each instruction retired across the regression (log scale)"
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.bold = True
    pl = ch.plots[0]
    pl.gap_width = 40
    pl.series[0].format.fill.solid()
    pl.series[0].format.fill.fore_color.rgb = BLUE
    va = ch.value_axis
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    va.format.line.fill.background()
    va.has_title = False
    scaling = va._element.find(qn("c:scaling"))
    lb = etree.SubElement(scaling, qn("c:logBase"))
    lb.set("val", "10")
    scaling.remove(lb)
    scaling.insert(0, lb)
    ch.category_axis.tick_labels.font.size = Pt(13)
    caption(s, X0, 10.65, W0, "Fig. 3: Every instruction executed at least once; ECALL and EBREAK appear once each, in their own halt tests")

    # ---- 22. demo 1
    s = nxt("Demonstration: Program Execution (1/2)")
    picture(s, os.path.join(FIG, "fig1_reset_fetch.png"), X0 + 1.2, 3.2, w=16.7)
    caption(s, X0, 10.15, W0, "Fig. 4: Reset is released at 30 ns; from then on one instruction retires every 10 ns clock")
    banner(s, 10.6, "Single-cycle execution: the PC, decoded instruction, register write and value change together on each clock edge.", h=0.7, size=22)

    # ---- 23. demo 2
    s = nxt("Demonstration: Program Execution (2/2)")
    picture(s, os.path.join(FIG, "fig2_store_load.png"), X0, 3.3, w=9.3)
    caption(s, X0, 8.0, 9.3, "Fig. 5: t07_store: four sb move the strobe 0001 to 1000; lw reads 0x44332211")
    picture(s, os.path.join(FIG, "fig4_illegal_halt.png"), X0 + 9.8, 3.3, w=9.3)
    caption(s, X0 + 9.8, 8.0, 9.3, "Fig. 6: e01_illegal: the mul encoding does not retire; core halts with ILLEGAL")
    hw = (W0 - 0.5) / 2
    card(s, X0, 8.7, hw, 2.4, "Memory integration at work", [
        ("Byte strobes reach DMEM; the load returns all four bytes in one word.", {"size": 22})], CARD1, head_size=26)
    card(s, X0 + hw + 0.5, 8.7, hw, 2.4, "Error handling", [
        ("No register is written after the fault and halt_cause reads ILLEGAL.", {"size": 22})], CARD2, head_size=26)

    # ---- 24. demo monitor
    s = nxt("Demonstration: Self-Check Monitor at Run Time")
    picture(s, os.path.join(FIG, "fig3_monitor.png"), X0, 3.3, w=13.0)
    caption(s, X0, 9.0, 13.0, "Fig. 7: t09_monitor: the signature changes at every retirement")
    card(s, 15.4, Y0, 5.69, 7.6, "What it shows", [
        "Signature updates on every instruction",
        "sw to 0xFFFFFF00 re-seeds it with 0x1234abcd",
        "lw reads the same value back",
        "instret counts each retirement",
        "Hardware signature matched the ISS in 30 / 30 programs"], CARD1, size=22, head_size=28)
    banner(s, 9.7, "The CRC-32 demo program computes 0xCBF43926 in 999 instructions, with signature 0xd06bea9f matching the golden model.", w=13.0, h=1.4, size=22)

    # ---- 25. area
    s = nxt("Results: Synthesis Area (Artix-7 xc7a35t)")
    caption(s, X0, 3.3, 10.0, "Table 8: Core area, out-of-context synthesis, Vivado 2025.2", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, 10.0, [
        ["Configuration", "LUTs", "LUT-RAM", "FFs", "CARRY4"],
        ["Core, MON_EN = 0", "755", "48", "35", "28"],
        ["Core, MON_EN = 1", "999", "48", "139", "36"],
        ["Monitor overhead", "+244", "0", "+104", "+8"],
    ], [4.0, 1.5, 1.7, 1.4, 1.6], row_h=0.8, body_size=21)
    text(s, X0, 7.3, 10.0, 3.8, [
        ("No DSP blocks and no block RAM", {"bullet": True}),
        ("Register file uses 48 LUTs as distributed RAM", {"bullet": True}),
        ("Monitor flip-flops: 32 signature + 40 bitmap + 32 counter", {"bullet": True}),
        ("Lockstep (Trikarenos) costs over 2x the core; the monitor costs about one third", {"bullet": True})], size=23)
    cd = CategoryChartData()
    cd.categories = ["ALU", "Register file", "Decoder", "Monitor"]
    cd.add_series("LUTs", (269, 113, 101, 197))
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(12.5), Inches(3.3), Inches(8.59), Inches(7.3), cd)
    ch = gf.chart
    style_chart(ch, 16)
    ch.has_legend = False
    ch.has_title = True
    ch.chart_title.text_frame.text = "LUTs per block (MON_EN = 1, hierarchy kept)"
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.bold = True
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.has_data_labels = True
    pl.data_labels.font.size = Pt(16)
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.series[0].format.fill.solid()
    pl.series[0].format.fill.fore_color.rgb = BLUE
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.reverse_order = True
    caption(s, 12.5, 10.65, 8.59, "Fig. 8: The ALU is the largest block")

    # ---- 26. timing
    s = nxt("Results: Timing after Place and Route")
    caption(s, X0, 3.3, W0, "Table 9: SoC (core + 4 KB IMEM + 4 KB DMEM), 10 ns constraint, Fmax = 1000 / (10 - WNS)", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, W0, [
        ["SoC configuration", "Total LUTs", "FFs", "Fmax post-synth", "Fmax post-route", "Logic levels"],
        ["MON_EN = 0", "2235", "152", "53.5 MHz", "53.9 MHz", "18"],
        ["MON_EN = 1", "2597", "273", "50.5 MHz", "51.3 MHz", "21"],
    ], [4.0, 2.6, 1.8, 3.4, 3.4, 2.6], row_h=0.8, body_size=22)
    hw = (W0 - 0.5) / 2
    card(s, X0, 6.6, hw, 4.5, "Critical path", [
        "pc_q to IMEM read, decode, register read, ALU, DMEM read, load align, register write",
        "About 81% of the delay is routing",
        "CPI = 1, so 53.9 MHz = 53.9 million instructions per second"], CARD1, size=26)
    card(s, X0 + hw + 0.5, 6.6, hw, 4.5, "Cost of the monitor", [
        "-2.6 MHz (-4.8%)",
        "Comes from the extra read-back multiplexer on the load path",
        "A 2- or 3-stage pipeline would raise Fmax; the monitor works unchanged"], CARD2, size=26)

    # ---- 27. fault injection
    s = nxt("Results: Fault Detection by the Signature")
    vals = [("1024", "stuck-at faults injected"), ("896", "architecturally visible"),
            ("100%", "caught by signature"), ("11", "silent corruptions caught only by signature")]
    sw4 = (W0 - 3 * 0.3) / 4
    for i, (v, l) in enumerate(vals):
        stat(s, X0 + i * (sw4 + 0.3), 3.3, sw4, 1.75, v, l, vsize=40)
    cd = CategoryChartData()
    cd.categories = ["Fibonacci", "Bubble sort", "Soft mul/div", "CRC-32"]
    cd.add_series("Visible faults", (225, 256, 192, 223))
    cd.add_series("Caught by software checks", (223, 254, 188, 220))
    cd.add_series("Caught by signature", (225, 256, 192, 223))
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(X0), Inches(5.3), Inches(12.6), Inches(5.3), cd)
    ch = gf.chart
    style_chart(ch, 16)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(16)
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.has_data_labels = True
    pl.data_labels.font.size = Pt(13)
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    for ser, c in zip(pl.series, (RGBColor(0x9C, 0xA3, 0xAF), RGBColor(0xE0, 0x8E, 0x2B), BLUE)):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = c
    ch.value_axis.maximum_scale = 290
    ch.value_axis.minimum_scale = 0
    ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    caption(s, X0, 10.65, 12.6, "Fig. 9: 256 faults per program on ALU result, both register ports and load data")
    card(s, 15.0, 5.3, 6.09, 5.8, "Reading the result", [
        "Software checks caught 885 of 896 (98.8%)",
        "Signature caught all 896",
        "128 masked faults did not change the signature: no false alarms",
        "Ground truth: independent 64-bit FNV-1a hash of the full trace"], CARD1, size=21, head_size=26)

    # ---- 28. targets vs achieved
    s = nxt("Design Targets versus Achieved")
    caption(s, X0, 3.3, W0, "Table 10: Targets set at the start and results obtained", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, W0, [
        ["Target", "Requirement", "Achieved"],
        ["Simulation pass rate", "All tests pass", "30 / 30 programs, 3478 / 3478 unit checks"],
        ["Instruction coverage", "All supported instructions", "40 / 40, measured by the on-chip bitmap"],
        ["Core area", "Under 1000 LUTs on Artix-7", "755 LUTs (999 with monitor)"],
        ["Timing", "Report post-route Fmax", "53.9 MHz (51.3 MHz with monitor)"],
        ["Novel factor", "Measure cost and benefit", "+244 LUTs; 100% of visible faults detected"],
    ], [4.2, 5.6, 9.3], row_h=0.95, body_size=22)
    banner(s, 10.0, "Every target set at the start was met in simulation and in the Vivado reports.")

    # ---- 29. discussion
    s = nxt("Discussion and Limitations")
    hw = (W0 - 0.5) / 2
    card(s, X0, Y0, hw, 7.6, "What worked", [
        "Three independent checking layers: no RTL bug escaped, and the ISS even caught a test bug",
        "Commit port served both the testbench and the monitor",
        "Shared adder and shifter kept the ALU small",
        "Monitor caught silent corruptions that self-checking programs missed"], GREEN, GREEN_T, size=28, head_size=34)
    card(s, X0 + hw + 0.5, Y0, hw, 7.6, "Limitations", [
        "Single-cycle path limits Fmax to about 54 MHz",
        "Asynchronous-read memories rule out block RAM",
        "32-bit MISR aliases with probability about 2^-32",
        "Simulated and synthesised only; not run on an FPGA board"], WARM, WARM_T, size=28, head_size=34)

    # ---- 30. course outcomes
    s = nxt("Mapping to Course Outcomes")
    caption(s, X0, 3.3, W0, "Table 11: Where each rubric item is addressed", align=PP_ALIGN.LEFT)
    table(s, X0, 3.85, W0, [
        ["CO", "Rubric item", "Where it appears in the project"],
        ["CO1 (a)", "Role of RISC-V in SoCs, objectives, survey of simple cores", "Introduction, objectives, Tables 1 and 2"],
        ["CO1 (b)", "Datapath and control for the subset", "Datapath figure, control table, decoder"],
        ["CO2 (a)", "RTL with directed testbenches per instruction class", "rtl/*.sv, t01-t09, e01-e07, unit testbenches"],
        ["CO2 (b)", "Integration of IMEM, DMEM and register file", "scrv_soc.sv, memory map, store/load waveform"],
        ["CO3 (a)", "Core datapath units as custom hardware", "ALU, register file, decoder, self-check monitor"],
        ["CO3 (b)", "Test programs in RISC-V assembly loaded into memory", "20 .S programs, rvasm.py, $readmemh"],
        ["CO4 (a)", "Pass rate, coverage, area and timing", "100%, 40 / 40, 755 LUTs, 53.9 MHz"],
        ["CO4 (b)", "Demonstration, paper and PPT", "xsim waveforms, IEEE Access paper, this deck"],
    ], [2.0, 8.2, 8.9], row_h=0.8, body_size=20)

    # ---- 31. learning outcomes
    s = nxt("Learning Outcomes")
    w3 = (W0 - 0.8) / 3
    card(s, X0, Y0, w3, 7.6, "Technical skills", [
        "Writing synthesizable SystemVerilog",
        "Self-checking testbenches in Vivado xsim",
        "Vivado synthesis, place and route, timing reports",
        "Python tooling: assembler and ISS"], CARD1, size=27, head_size=32)
    card(s, X0 + w3 + 0.4, Y0, w3, 7.6, "Conceptual understanding", [
        "RV32I encoding and the single-cycle datapath",
        "Control signal design per instruction class",
        "Signature compaction and aliasing",
        "Why routing dominates FPGA timing"], CARD2, size=27, head_size=32)
    card(s, X0 + 2 * (w3 + 0.4), Y0, w3, 7.6, "Professional skills", [
        "Planning verification before writing RTL",
        "Reproducible results from one script",
        "Writing an IEEE Access style paper",
        "Team work under faculty guidance"], CARD1, size=27, head_size=32)

    # ---- 32. applications
    s = nxt("Applications")
    apps = ["Control core in a small SoC", "Teaching and lab processor", "FPGA soft core for simple control",
            "Power-on self-test of a deployed core", "Field check after radiation or ageing", "Coverage closure in verification",
            "Fault-injection research", "Base for a pipelined RISC-V core", "Golden model and test-suite reuse"]
    gw, gh = (W0 - 0.6) / 3, 2.3
    for i, a in enumerate(apps):
        cx = X0 + (i % 3) * (gw + 0.3)
        cy = Y0 + (i // 3) * (gh + 0.3)
        box(s, cx, cy, gw, gh, CARD1 if (i + i // 3) % 2 == 0 else CARD2, LINE)
        text(s, cx + 0.3, cy, gw - 0.6, gh, [(a, {"align": PP_ALIGN.CENTER})], size=26, bold=True, color=BLUE,
             anchor=MSO_ANCHOR.MIDDLE)

    # ---- 33. conclusion
    s = nxt("Conclusion")
    hw = (W0 - 0.5) / 2
    card(s, X0, Y0, hw, 5.9, "What was designed", [
        "Single-cycle core for 40 RV32I instructions in SystemVerilog",
        "SoC with 4 KB IMEM, 4 KB DMEM and register file",
        "On-chip signature and coverage monitor",
        "Assembler, golden ISS and one-command regression"], CARD1, size=26, head_size=32)
    card(s, X0 + hw + 0.5, Y0, hw, 5.9, "What was found", [
        "100% pass rate over 3478 checks and 30 programs",
        "40 / 40 instructions covered, measured in hardware",
        "755 LUTs, 35 FFs; 53.9 MHz after routing",
        "Signature detected every visible fault, including 11 silent ones"], CARD2, size=26, head_size=32)
    banner(s, 9.75, "A small RISC-V core can report its own correctness and coverage for about one third extra area.", h=1.2, size=26)

    # ---- 34. future scope
    s = nxt("Future Scope")
    fut = ["2- or 3-stage pipeline for higher Fmax", "Block-RAM memories with synchronous read",
           "Run on an FPGA board and read the signature over UART", "64-bit MISR to cut aliasing",
           "Add the M extension (multiply/divide)", "CSR and trap support (Zicsr)",
           "Run the official riscv-tests suite", "Formal checks through the RVFI commit port"]
    fw, fh = (W0 - 3 * 0.33) / 4, 3.66
    for i, f in enumerate(fut):
        cx = X0 + (i % 4) * (fw + 0.33)
        cy = Y0 + (i // 4) * (fh + 0.33)
        box(s, cx, cy, fw, fh, CARD1 if i % 2 == 0 else CARD2, LINE)
        num_circle(s, cx + 0.28, cy + 0.27, i + 1, d=0.77)
        text(s, cx + 0.28, cy + 1.2, fw - 0.5, fh - 1.4, [f], size=25)

    # ---- 35. references
    s = nxt("References")
    refs = ["RISC-V International, The RISC-V Instruction Set Manual, Volume I: Unprivileged Architecture.",
            "D. A. Patterson and J. L. Hennessy, Computer Organization and Design RISC-V Edition, Morgan Kaufmann, 2017, ch. 4.",
            "YosysHQ, PicoRV32, github.com/YosysHQ/picorv32; O. Kindgren, SERV, github.com/olofk/serv.",
            "DarkRISCV, github.com/darklife/darkriscv; SpinalHDL, VexRiscv, github.com/SpinalHDL/VexRiscv; lowRISC, Ibex, github.com/lowRISC/ibex.",
            "S. Bandara, A. Ehret, D. Kava and M. A. Kinsy, \"BRISC-V: An open-source architecture design space exploration toolbox,\" ACM/SIGDA FPGA, 2019.",
            "R. Kande et al., \"TheHuzz: Instruction fuzzing of processors using golden-reference models,\" USENIX Security, 2022.",
            "J. Huo et al., \"Lyra: A hardware-accelerated RISC-V verification framework with generative model-based processor fuzzing,\" arXiv:2512.13686, 2025.",
            "E. Kaja et al., \"An automated and effective approach for SBST generation targeting RISC-V CPUs,\" IEEE DFT, 2024.",
            "S. Mulhem et al., \"Secure software/hardware hybrid in-field testing for system-on-chip,\" arXiv:2410.05109, 2024.",
            "M. Rogenmoser and L. Benini, \"Trikarenos: A fault-tolerant RISC-V-based microcontroller for CubeSats in 28nm,\" IEEE ICECS, 2023.",
            "YosysHQ, riscv-formal (RISC-V Formal Interface); RISC-V Software Source, riscv-tests, GitHub."]
    text(s, X0, 3.3, W0, 8.0, [("[%d]  %s" % (i + 1, r), {"space": 8}) for i, r in enumerate(refs)], size=19)

    # ---- closing slide page number
    for sh in closing.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip().isdigit():
            set_text(sh, str(n[0] + 1))

    left = list(it)
    assert not left, "unused content slides: %d" % len(left)
    prs.save(out)
    print("saved", out, "slides:", len(prs.slides))


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
