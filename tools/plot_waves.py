#!/usr/bin/env python3
"""
plot_waves.py - report-ready timing diagrams from Vivado xsim waveforms.

  1. compiles + elaborates tb_soc with signal visibility (xelab --debug typical)
  2. runs selected test programs with +VCD=<file> (one xsim run per figure)
  3. parses the VCD and draws a timing diagram per figure (matplotlib), with
     derived rows decoded for humans: instruction mnemonic, ABI register name,
     memory address only on loads/stores, halt-cause names

Output: docs/waveforms/<figure>.png        (requires: Vivado, matplotlib)
Usage:  python tools/plot_waves.py [--vivado <bin dir>]
"""
import argparse
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402
from matplotlib.patches import Polygon               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rvasm                                        # noqa: E402
import rviss                                        # noqa: E402
from run_regression import Vivado, DEFAULT_VIVADO, fwd  # noqa: E402

CORE = "tb_soc.dut.u_core."
ABI = rvasm.ABI
HALT = {0: "none", 1: "ENV", 2: "ILLEGAL", 3: "MISALIGN"}
PERIOD = 10.0           # ns, tb_soc clock


# ---------------------------------------------------------------------------
# minimal VCD reader
# ---------------------------------------------------------------------------
class Signal:
    def __init__(self, width):
        self.width = width
        self.times = []
        self.vals = []

    def add(self, t, v):
        if self.times and self.times[-1] == t:
            self.vals[-1] = v           # several deltas at one time -> keep the last
        else:
            self.times.append(t)
            self.vals.append(v)

    def at(self, t):
        lo, hi, idx = 0, len(self.times) - 1, -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if self.times[mid] <= t:
                idx, lo = mid, mid + 1
            else:
                hi = mid - 1
        return None if idx < 0 else self.vals[idx]


def read_vcd(path):
    sigs, by_id, scope = {}, {}, []
    scale = 1.0
    t = 0.0
    with open(path) as f:
        text = f.read()
    head, _, body = text.partition("$enddefinitions")
    m = re.search(r"\$timescale\s+(\d+)\s*(\w+)\s+\$end", head)
    if m:
        scale = int(m.group(1)) * {"s": 1e9, "ms": 1e6, "us": 1e3, "ns": 1.0, "ps": 1e-3, "fs": 1e-6}[m.group(2)]
    for tok in re.finditer(r"\$scope\s+\w+\s+(\S+)\s+\$end|\$upscope\s+\$end|\$var\s+\w+\s+(\d+)\s+(\S+)\s+(\S+)", head):
        if tok.group(1):
            scope.append(tok.group(1))
        elif tok.group(0).startswith("$upscope"):
            scope.pop()
        else:
            width, ident, name = int(tok.group(2)), tok.group(3), tok.group(4)
            full = ".".join(scope + [name])
            s = by_id.get(ident) or Signal(width)
            by_id[ident] = s
            sigs[full] = s
    for line in body.split("\n"):
        line = line.strip()
        if not line or line.startswith("$"):
            continue
        c = line[0]
        if c == "#":
            t = int(line[1:]) * scale
        elif c in "bB":
            bits, ident = line[1:].split()
            v = None if re.search(r"[xXzZ]", bits) else int(bits, 2)
            if ident in by_id:
                by_id[ident].add(t, v)
        elif c in "01xXzZ":
            ident = line[1:]
            if ident in by_id:
                by_id[ident].add(t, None if c in "xXzZ" else int(c))
    return sigs


# ---------------------------------------------------------------------------
# figure description: rows are (label, kind, fn(sig_at, t) -> value/text)
# ---------------------------------------------------------------------------
def h8(v):
    return "" if v is None else f"{v:08x}"


def mnemonic(g, t):
    if g("tb_soc.rst", t):
        return "reset"
    if g(CORE + "halted", t):
        return "halted"
    if g(CORE + "c_valid", t):
        return rviss.NAMES[g(CORE + "c_id", t)]
    return "fault"


def rd_name(g, t):
    return ABI[g(CORE + "c_rd", t)] if g(CORE + "c_valid", t) and g(CORE + "c_rd_we", t) else ""


def rd_value(g, t):
    return h8(g(CORE + "c_rd_wdata", t)) if g(CORE + "c_valid", t) and g(CORE + "c_rd_we", t) else ""


def mem_addr(g, t):
    if g(CORE + "c_valid", t) and (g(CORE + "c_mem_re", t) or g(CORE + "c_mem_we", t)):
        return h8(g(CORE + "c_mem_addr", t))
    return ""


def store_only(name, fmt):
    def f(g, t):
        if g(CORE + "c_valid", t) and g(CORE + "c_mem_we", t):
            return fmt(g(CORE + name, t))
        return ""
    return f


def load_only(name):
    def f(g, t):
        if g(CORE + "c_valid", t) and g(CORE + "c_mem_re", t):
            return h8(g(CORE + name, t))
        return ""
    return f


PC = ("PC", "bus", lambda g, t: h8(g(CORE + "pc_q", t)))
INSTR = ("instruction", "bus", lambda g, t: h8(g(CORE + "instr", t)))
DEC = ("decoded", "bus", mnemonic)
RD = ("rd written", "bus", rd_name)
RDV = ("rd value", "bus", rd_value)
CLK = ("clk", "clock", lambda g, t: g("tb_soc.clk", t))
RST = ("rst", "bit", lambda g, t: g("tb_soc.rst", t))

FIGURES = [
    {
        "name": "fig1_reset_fetch",
        "test": "a04_crc32", "start": ("time", 0.0), "cycles": 13,
        "title": "Reset releases at 30 ns; then one instruction retires every clock, including a jump",
        "rows": [CLK, RST, PC, INSTR, DEC,
                 ("retire", "bit", lambda g, t: g(CORE + "c_valid", t)), RD, RDV],
    },
    {
        "name": "fig2_store_load",
        "test": "t07_store", "start": ("src", "li   a2, 0x11"), "cycles": 11,
        "title": "Four byte stores move the strobe across the word; the load reads back 0x44332211",
        "rows": [CLK, PC, DEC,
                 ("mem address", "bus", mem_addr),
                 ("byte strobes", "bus", store_only("c_mem_wstrb", lambda v: f"{v:04b}")),
                 ("store data", "bus", store_only("c_mem_wdata", h8)),
                 ("load data", "bus", load_only("dmem_rdata")),
                 RD, RDV],
    },
    {
        "name": "fig3_monitor",
        "test": "t09_monitor", "start": ("src", "li   gp, 12"), "cycles": 11,
        "title": "The signature changes every retirement; sw re-seeds it and lw reads 0x1234abcd back",
        "rows": [CLK, PC, DEC,
                 ("mem address", "bus", mem_addr),
                 ("signature", "bus", lambda g, t: h8(g(CORE + "mon_sig", t))),
                 ("instret", "bus", lambda g, t: str(g(CORE + "mon_instret", t))),
                 RD, RDV],
    },
    {
        "name": "fig4_illegal_halt",
        "test": "e01_illegal", "start": ("time", 0.0), "cycles": 10,
        "title": "An unsupported mul encoding is not retired: the core halts with cause ILLEGAL",
        "rows": [CLK, RST, PC, INSTR, DEC,
                 ("retire", "bit", lambda g, t: g(CORE + "c_valid", t)),
                 ("halted", "bit", lambda g, t: g(CORE + "halted", t)),
                 ("halt cause", "state", lambda g, t: HALT.get(g(CORE + "halt_cause", t), "")),
                 RD, RDV],
    },
]


# ---------------------------------------------------------------------------
# drawing
# ---------------------------------------------------------------------------
INK, QUIET, LINE, FILL, ACC = "#1f1f1f", "#6b6b6b", "#444444", "#f2f1ed", "#2b6cb0"


def draw(fig_spec, sigs, t0, out_png):
    def g(name, t):
        s = sigs.get(name)
        if s is None:
            raise KeyError(f"signal {name} not in VCD")
        return s.at(t)

    n = fig_spec["cycles"]
    t_end = max(s.times[-1] for s in sigs.values() if s.times)
    t1 = min(t0 + n * PERIOD, t_end)
    t1 = 5.0 + PERIOD * ((t1 - 5.0) // PERIOD)           # end on a rising clock edge
    rows = fig_spec["rows"]

    def instr_boundary(t):
        """a rising clock edge at which an instruction retired"""
        return g("tb_soc.clk", t) == 1 and g("tb_soc.clk", t - 0.1) == 0 and g(CORE + "c_valid", t - 0.5) == 1
    # every change time in the window (any signal) -> candidate segment edges
    edges = {t0, t1}
    for s in sigs.values():
        for tt in s.times:
            if t0 < tt < t1:
                edges.add(tt)
    edges = sorted(edges)

    row_h, label_w, plot_w = 0.27, 1.05, 6.15
    fig_h = 0.55 + row_h * len(rows) + 0.35
    fig = plt.figure(figsize=(label_w + plot_w + 0.15, fig_h), dpi=220)
    ax = fig.add_axes([label_w / (label_w + plot_w + 0.15), 0.35 / fig_h,
                       plot_w / (label_w + plot_w + 0.15), (row_h * len(rows)) / fig_h])
    ax.set_xlim(t0, t1)
    ax.set_ylim(0, len(rows))
    ax.axis("off")
    fig.text(0.012, 1 - 0.22 / fig_h, fig_spec["title"], fontsize=8.2, fontweight="bold", color=INK, va="center")
    fig.text(0.012, 1 - 0.40 / fig_h, f"Vivado xsim, program {fig_spec['test']}, {t0:.0f} to {t1:.0f} ns (10 ns clock)",
             fontsize=6.4, color=QUIET, va="center")

    # clock-edge guides
    first_edge = 5.0 + PERIOD * max(0, int((t0 - 5.0) // PERIOD))
    e = first_edge
    while e <= t1:
        if e >= t0:
            ax.axvline(e, color="#d9d7d0", lw=0.5, zorder=0)
        e += PERIOD
    slant = 0.35
    for i, (label, kind, fn) in enumerate(rows):
        y0 = len(rows) - 1 - i
        lo, hi = y0 + 0.2, y0 + 0.8
        ax.text(t0 - 0.012 * (t1 - t0), y0 + 0.5, label, ha="right", va="center", fontsize=7, color=INK,
                clip_on=False)
        # segments from the union of edges
        segs = []
        for a, b in zip(edges[:-1], edges[1:]):
            v = fn(g, (a + b) / 2)
            if segs and segs[-1][2] == v and (kind != "bus" or not instr_boundary(a)):
                segs[-1][1] = b
            else:
                segs.append([a, b, v])
        if kind in ("bit", "clock"):
            xs, ys = [], []
            for a, b, v in segs:
                lvl = hi if v else lo
                xs += [a, b]
                ys += [lvl, lvl]
            ax.plot(xs, ys, color=LINE if kind == "clock" else ACC, lw=0.9, solid_joinstyle="miter")
            continue
        for a, b, v in segs:
            if v in ("", None):
                ax.plot([a, b], [y0 + 0.5, y0 + 0.5], color="#b5b3ab", lw=0.7)
                continue
            s = min(slant, (b - a) / 3)
            poly = [(a, y0 + 0.5), (a + s, hi), (b - s, hi), (b, y0 + 0.5), (b - s, lo), (a + s, lo)]
            ax.add_patch(Polygon(poly, closed=True, facecolor=FILL, edgecolor=LINE, lw=0.6))
            txt = str(v)
            seg_in = (b - a) / (t1 - t0) * plot_w                  # segment width, inches
            fits = lambda s_, f_: len(s_) * 0.6 * f_ / 72 <= seg_in - 0.04
            fs = 6.3
            if not fits(txt, fs):
                fs = 5.4
            if not fits(txt, fs) and re.fullmatch(r"[0-9a-f]{8}", txt):
                txt = txt.lstrip("0") or "0"                      # half-cycle segment: drop leading zeros
            if fits(txt, fs):
                ax.text((a + b) / 2, y0 + 0.5, txt, ha="center", va="center", fontsize=fs,
                        family="DejaVu Sans Mono", color=INK)
    # time axis
    ticks = []
    e = first_edge
    while e <= t1:
        if e >= t0:
            ticks.append(e)
        e += PERIOD
    for k, tk in enumerate(ticks):
        if k % 2 == 0 and tk - t0 > 3.0:          # no number right under the "time (ns)" label
            ax.text(tk, -0.25, f"{tk:.0f}", ha="center", va="top", fontsize=5.8, color=QUIET)
    ax.text(t0 - 0.012 * (t1 - t0), -0.25, "time (ns)", ha="right", va="top", fontsize=5.8, color=QUIET,
            clip_on=False)
    fig.savefig(out_png, dpi=220, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vivado", default=os.environ.get("VIVADO_BIN", DEFAULT_VIVADO))
    a = ap.parse_args()

    build = os.path.join(ROOT, "build", "xsim_wave")
    swdir = os.path.join(ROOT, "build", "sw")
    outdir = os.path.join(ROOT, "docs", "waveforms")
    for d in (build, swdir, outdir, os.path.join(build, "out")):
        os.makedirs(d, exist_ok=True)

    viv = Vivado(a.vivado, build)
    print("[wave] compiling tb_soc with signal visibility")
    viv.compile()
    viv.run("xelab", "--debug typical --timescale 1ns/1ps -s tb_soc_wave work.tb_soc", "xelab_wave.log")

    for spec in FIGURES:
        name = spec["test"]
        asm = rvasm.Assembler()
        text, data, listing = asm.assemble(os.path.join(ROOT, "sw", "tests", name + ".S"))
        pre = os.path.join(swdir, name)
        rvasm.write_hex(pre + ".imem.hex", text)
        rvasm.write_hex(pre + ".dmem.hex", data if data else bytes(4))
        lst = os.path.join(build, f"{spec['name']}.lst")
        with open(lst, "w") as f:
            f.write(f"{name} {fwd(pre + '.imem.hex')} {fwd(pre + '.dmem.hex')} 50000\n")
        vcd = os.path.join(build, f"{spec['name']}.vcd")
        viv.run("xsim", f'tb_soc_wave -R -testplusarg "TESTLIST={fwd(lst)}" '
                        f'-testplusarg "OUTDIR={fwd(os.path.join(build, "out"))}" -testplusarg "VCD={fwd(vcd)}"',
                f"xsim_{spec['name']}.log")
        sigs = read_vcd(vcd)

        kind, val = spec["start"]
        if kind == "time":
            t0 = val
        else:
            # PC of the first statement whose source text matches, then the clock edge it starts on
            pc = next(int(l.split(":")[0], 16) for l in listing if l.split("    ", 1)[-1].strip() == val)
            s = sigs[CORE + "pc_q"]
            t0 = next(tt for tt, v in zip(s.times, s.vals) if v == pc)   # the clock edge it starts on
        out = os.path.join(outdir, spec["name"] + ".png")
        draw(spec, sigs, t0, out)
        print(f"[wave] {out}")


if __name__ == "__main__":
    main()
