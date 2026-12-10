#!/usr/bin/env python3
"""
run_regression.py - one-command verification flow for SCRV (Vivado xsim only)

  1. assemble every directed test in sw/tests/*.S  (tools/rvasm.py)
  2. generate + assemble constrained-random tests    (tools/gen_random.py)
  3. run every program on the golden ISS              (tools/rviss.py)
  4. compile / elaborate / simulate the RTL with Vivado xvlog/xelab/xsim
       - unit testbenches: tb_alu, tb_regfile, tb_decoder
       - system testbench: tb_soc (all programs back-to-back)
  5. compare RTL vs ISS: full commit trace, final GPRs, DMEM, TOHOST verdict,
     halt cause, hardware signature, instret and coverage bitmap
  6. [--fi] stuck-at fault-injection campaign for the novel signature unit
  7. write results/regression.md, results/regression.csv, results/fault_injection.md

Usage:  python tools/run_regression.py [--random N] [--fi] [--vivado <bin dir>]
"""
import argparse
import csv
import glob
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rvasm      # noqa: E402
import rviss      # noqa: E402
import gen_random # noqa: E402

DEFAULT_VIVADO = r"C:\AMDDesignTools\2025.2\Vivado\bin"
RTL = ["scrv_pkg.sv", "scrv_alu.sv", "scrv_regfile.sv", "scrv_decoder.sv",
       "scrv_monitor.sv", "scrv_core.sv", "scrv_soc.sv"]
UNIT_TBS = ["tb_alu", "tb_regfile", "tb_decoder"]
FI_WORKLOADS = ["a01_fibonacci", "a02_bubble_sort", "a03_soft_muldiv", "a04_crc32"]
FI_SITES = {0: "ALU result", 1: "RS1 read port", 2: "RS2 read port", 3: "load data"}
MAX_CYCLES = 50000


def p(*a):
    print(*a, flush=True)


def fwd(path):
    return os.path.abspath(path).replace("\\", "/")


# ---------------------------------------------------------------------------
# Vivado helpers
# ---------------------------------------------------------------------------
class Vivado:
    def __init__(self, bindir, workdir):
        self.bin = bindir
        self.work = workdir
        os.makedirs(workdir, exist_ok=True)

    def run(self, tool, args, log):
        exe = os.path.join(self.bin, tool + ".bat")
        if not os.path.exists(exe):
            sys.exit(f"ERROR: {exe} not found - pass --vivado <Vivado bin dir>")
        cmd = f'"{exe}" {args}'
        with open(os.path.join(self.work, log), "w") as lf:
            r = subprocess.run(cmd, shell=True, cwd=self.work, stdout=lf, stderr=subprocess.STDOUT)
        text = open(os.path.join(self.work, log), errors="replace").read()
        if r.returncode != 0 or re.search(r"^ERROR:", text, re.M):
            p(text[-3000:])
            sys.exit(f"ERROR: {tool} failed (see {os.path.join(self.work, log)})")
        return text

    def compile(self, defines=()):
        srcs = " ".join(f'"{fwd(os.path.join(ROOT, "rtl", f))}"' for f in RTL)
        tbs = " ".join(f'"{fwd(f)}"' for f in sorted(glob.glob(os.path.join(ROOT, "tb", "*.sv"))))
        d = " ".join(f"-d {x}" for x in defines)
        self.run("xvlog", f"--sv {d} {srcs} {tbs}", "xvlog.log")

    def elab(self, top):
        self.run("xelab", f"--debug off --timescale 1ns/1ps -s {top}_snap work.{top}", f"xelab_{top}.log")

    def sim(self, top, plusargs=()):
        pa = " ".join(f'-testplusarg "{x}"' for x in plusargs)
        return self.run("xsim", f"{top}_snap -R {pa}", f"xsim_{top}.log")


# ---------------------------------------------------------------------------
# result parsing
# ---------------------------------------------------------------------------
def parse_trace(path):
    recs = []
    with open(path) as f:
        for line in f:
            t = line.split()
            if not t or t[0] != "C":
                continue
            v = [int(x, 16) if i not in (2, 3, 5, 6, 11) else int(x) for i, x in enumerate(t[1:])]
            # pc instr rd_we rd wdata mem_re mem_we addr wstrb wdata next_pc id
            pc, ins, rd_we, rd, wd, mre, mwe, ma, ws, mwd, npc, cid = v
            recs.append((pc, ins, rd_we, rd if rd_we else 0, wd if rd_we else 0,
                         mre, mwe, ma, ws, mwd, npc, cid))
    return recs


def parse_state(path):
    st = {"regs": [0] * 32, "mem": {}}
    with open(path) as f:
        for line in f:
            t = line.split()
            if not t:
                continue
            k = t[0]
            if k == "end":
                st["end"] = t[1]
            elif k in ("tohost", "sig", "cov", "tdig"):
                st[k] = int(t[1], 16)
            elif k in ("halt_cause", "cycles", "instret"):
                st[k] = int(t[1])
            elif k == "M":
                st["mem"][int(t[1], 16)] = int(t[2], 16)
            elif re.fullmatch(r"x\d+", k):
                st["regs"][int(k[1:])] = int(t[1], 16)
    return st


def expected_outcome(src):
    """Directed tests may declare '# EXPECT: halt=ILLEGAL|MISALIGN|ENV'."""
    with open(src) as f:
        m = re.search(r"#\s*EXPECT:\s*halt=(\w+)", f.read())
    if m:
        return ("HALT", {"ENV": 1, "ILLEGAL": 2, "MISALIGN": 3}[m.group(1).upper()])
    return ("TOHOST", 1)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--random", type=int, default=10, help="number of random tests (default 10)")
    ap.add_argument("--slots", type=int, default=400, help="instruction slots per random test")
    ap.add_argument("--fi", action="store_true", help="also run the fault-injection campaign")
    ap.add_argument("--vivado", default=os.environ.get("VIVADO_BIN", DEFAULT_VIVADO))
    a = ap.parse_args()

    t0 = time.time()
    build = os.path.join(ROOT, "build")
    swdir = os.path.join(build, "sw")
    outdir = os.path.join(build, "xsim", "out")
    resdir = os.path.join(ROOT, "results")
    for d in (swdir, outdir, resdir):
        os.makedirs(d, exist_ok=True)

    # ---------------- 1+2: build programs ----------------
    tests = []   # dict(name, kind, src, imem, dmem, expect)
    for src in sorted(glob.glob(os.path.join(ROOT, "sw", "tests", "*.S"))):
        tests.append({"name": os.path.splitext(os.path.basename(src))[0], "src": src,
                      "kind": "directed" if os.path.basename(src)[0] in "te" else "application"})
    for s in range(1, a.random + 1):
        src = os.path.join(swdir, f"r{s:03d}_random.S")
        with open(src, "w") as f:
            f.write(gen_random.gen(1000 + s, a.slots))
        tests.append({"name": f"r{s:03d}_random", "src": src, "kind": "random"})

    p(f"[1/5] assembling {len(tests)} programs")
    for t in tests:
        asm = rvasm.Assembler()
        text, data, listing = asm.assemble(t["src"])
        pre = os.path.join(swdir, t["name"])
        rvasm.write_hex(pre + ".imem.hex", text)
        rvasm.write_hex(pre + ".dmem.hex", data if data else bytes(4))
        with open(pre + ".lst", "w") as f:
            f.write("\n".join(listing) + "\n")
        t["imem"], t["dmem"] = pre + ".imem.hex", pre + ".dmem.hex"
        t["words"] = len(text) // 4
        t["expect"] = expected_outcome(t["src"]) if t["kind"] != "random" else ("TOHOST", 1)

    # ---------------- 3: golden ISS ----------------
    p("[2/5] running golden ISS")
    for t in tests:
        iss = rviss.ISS(rvasm.read_hex(t["imem"]), rvasm.read_hex(t["dmem"]))
        trace, end = iss.run(MAX_CYCLES)
        t["iss_trace"] = [c.key() for c in trace]
        t["iss_state"] = iss.state(end)

    # ---------------- 4: RTL simulation ----------------
    viv = Vivado(a.vivado, os.path.join(build, "xsim"))
    p("[3/5] Vivado xvlog/xelab: compiling RTL + testbenches")
    viv.compile()
    unit = {}
    for tb in UNIT_TBS:
        viv.elab(tb)
        log = viv.sim(tb)
        m = re.search(r"RESULT checks=(\d+) pass=(\d+) fail=(\d+)", log)
        unit[tb] = tuple(int(x) for x in m.groups()) if m else (0, 0, 1)
        p(f"      {tb:<11} checks={unit[tb][0]:5d} pass={unit[tb][1]:5d} fail={unit[tb][2]}")

    p(f"[4/5] Vivado xsim: tb_soc running {len(tests)} programs")
    lst = os.path.join(build, "xsim", "tests.lst")
    with open(lst, "w") as f:
        for t in tests:
            f.write(f"{t['name']} {fwd(t['imem'])} {fwd(t['dmem'])} {MAX_CYCLES}\n")
    viv.elab("tb_soc")
    viv.sim("tb_soc", [f"TESTLIST={fwd(lst)}", f"OUTDIR={fwd(outdir)}"])

    # ---------------- 5: compare ----------------
    p("[5/5] comparing RTL against the golden ISS")
    rows = []
    cov_union = 0
    cov_directed = 0
    id_hist = [0] * rviss.NUM_INSTR
    for t in tests:
        n = t["name"]
        rtl_trace = parse_trace(os.path.join(outdir, n + ".trace"))
        rs = parse_state(os.path.join(outdir, n + ".state"))
        es = t["iss_state"]
        errs = []
        # (a) commit trace, instruction by instruction
        it = t["iss_trace"]
        if rtl_trace != it:
            k = next((i for i, (x, y) in enumerate(zip(rtl_trace, it)) if x != y), min(len(rtl_trace), len(it)))
            errs.append(f"trace mismatch at #{k} (rtl {len(rtl_trace)} vs iss {len(it)} records)")
        # (b) final architectural + monitor state
        if rs["regs"] != es["regs"]:
            bad = [i for i in range(32) if rs["regs"][i] != es["regs"][i]]
            errs.append(f"GPR mismatch x{bad}")
        if rs["mem"] != es["mem"]:
            errs.append("DMEM mismatch")
        for k in ("end", "tohost", "halt_cause", "sig", "instret", "cov"):
            if rs.get(k) != es.get(k):
                errs.append(f"{k}: rtl={rs.get(k)} iss={es.get(k)}")
        # (c) expected outcome (self-check verdict / expected halt)
        exp_end, exp_val = t["expect"]
        if exp_end == "TOHOST":
            outcome_ok = rs.get("end") == "TOHOST" and rs.get("tohost") == exp_val
        else:
            outcome_ok = rs.get("end") == "HALT" and rs.get("halt_cause") == exp_val
        if not outcome_ok:
            errs.append(f"unexpected outcome end={rs.get('end')} tohost={rs.get('tohost', 0):#x} "
                        f"halt={rs.get('halt_cause')}")
        cov_union |= rs.get("cov", 0)
        if t["kind"] != "random":
            cov_directed |= rs.get("cov", 0)
        for r in rtl_trace:
            id_hist[r[11]] += 1
        rows.append({
            "test": n, "kind": t["kind"], "words": t["words"],
            "instret": rs.get("instret", 0), "cycles": rs.get("cycles", 0),
            "end": rs.get("end"), "tohost": f"{rs.get('tohost', 0):08x}",
            "halt": rviss.HALT_NAMES.get(rs.get("halt_cause"), "?"),
            "sig_rtl": f"{rs.get('sig', 0):08x}", "sig_iss": f"{es['sig']:08x}",
            "cov": bin(rs.get("cov", 0)).count("1"),
            "trace_match": rtl_trace == it, "self_check": outcome_ok,
            "result": "PASS" if not errs else "FAIL", "notes": "; ".join(errs),
        })

    n_pass = sum(r["result"] == "PASS" for r in rows)
    unit_checks = sum(u[0] for u in unit.values())
    unit_pass = sum(u[1] for u in unit.values())
    total_instr = sum(r["instret"] for r in rows)
    cov_cnt = bin(cov_union).count("1")

    # ---------------- reports ----------------
    with open(os.path.join(resdir, "regression.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    md = []
    md.append("# SCRV regression report\n")
    md.append(f"Generated {time.strftime('%Y-%m-%d %H:%M')} by `tools/run_regression.py` "
              f"(simulator: Vivado xsim, `{a.vivado}`).\n")
    md.append("## Summary\n")
    md.append("| Metric | Value |\n|---|---|")
    md.append(f"| Program-level tests passed | **{n_pass} / {len(rows)}  ({100.0 * n_pass / len(rows):.1f} %)** |")
    md.append(f"| Unit-testbench checks passed | **{unit_pass} / {unit_checks}  "
              f"({100.0 * unit_pass / max(1, unit_checks):.1f} %)** |")
    md.append(f"| Instruction coverage (hardware ICM, union) | **{cov_cnt} / {rviss.NUM_INSTR}  "
              f"({100.0 * cov_cnt / rviss.NUM_INSTR:.1f} %)** |")
    cov_d = bin(cov_directed).count("1")
    md.append(f"| Instruction coverage, directed tests only (no random) | {cov_d} / {rviss.NUM_INSTR}  "
              f"({100.0 * cov_d / rviss.NUM_INSTR:.1f} %) |")
    md.append(f"| Retired instructions compared against the ISS | {total_instr} |")
    md.append(f"| RTL-vs-ISS commit-trace matches | {sum(r['trace_match'] for r in rows)} / {len(rows)} |")
    md.append(f"| Hardware signature == ISS signature | "
              f"{sum(r['sig_rtl'] == r['sig_iss'] for r in rows)} / {len(rows)} |\n")

    md.append("## Unit testbenches\n")
    md.append("| Testbench | Checks | Pass | Fail |\n|---|---|---|---|")
    for tb, (c, ps, fl) in unit.items():
        md.append(f"| `{tb}` | {c} | {ps} | {fl} |")
    md.append("")

    md.append("## Program-level tests (tb_soc)\n")
    md.append("| Test | Kind | Instret | End | Verdict | HW signature | ISS signature | Cov | Result |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        verdict = f"TOHOST={r['tohost']}" if r["end"] == "TOHOST" else f"halt={r['halt']}"
        md.append(f"| `{r['test']}` | {r['kind']} | {r['instret']} | {r['end']} | {verdict} | "
                  f"`{r['sig_rtl']}` | `{r['sig_iss']}` | {r['cov']} | "
                  f"{'PASS' if r['result'] == 'PASS' else '**FAIL** ' + r['notes']} |")
    md.append("")

    md.append("## Per-instruction coverage (retire counts over the whole regression)\n")
    md.append("| Instruction | Retired | | Instruction | Retired |\n|---|---|---|---|---|")
    half = (rviss.NUM_INSTR + 1) // 2
    for i in range(half):
        j = i + half
        left = f"`{rviss.NAMES[i]}` | {id_hist[i]}"
        right = f"`{rviss.NAMES[j]}` | {id_hist[j]}" if j < rviss.NUM_INSTR else " | "
        md.append(f"| {left} | | {right} |")
    missing = [rviss.NAMES[i] for i in range(rviss.NUM_INSTR) if not (cov_union >> i) & 1]
    md.append(f"\nInstructions never retired: {', '.join(missing) if missing else 'none'}\n")

    # ---------------- 6: fault injection ----------------
    if a.fi:
        md_fi = run_fi(a, tests, build, resdir)
        md.append("## Fault-injection campaign\n")
        md.append("See [fault_injection.md](fault_injection.md).\n")
        md.append(md_fi.split("## Summary", 1)[1].split("##", 1)[0] if "## Summary" in md_fi else "")

    with open(os.path.join(resdir, "regression.md"), "w") as f:
        f.write("\n".join(md) + "\n")

    p("")
    p("=" * 72)
    p(f"  program tests : {n_pass}/{len(rows)} PASS")
    p(f"  unit checks   : {unit_pass}/{unit_checks} PASS")
    p(f"  ISA coverage  : {cov_cnt}/{rviss.NUM_INSTR} instructions (hardware ICM)")
    p(f"  instructions  : {total_instr} retired, all compared against the ISS")
    for r in rows:
        if r["result"] != "PASS":
            p(f"  FAIL {r['test']}: {r['notes']}")
    p(f"  report        : {os.path.join(resdir, 'regression.md')}")
    p(f"  elapsed       : {time.time() - t0:.1f} s")
    p("=" * 72)
    return 0 if (n_pass == len(rows) and unit_pass == unit_checks) else 1


# ---------------------------------------------------------------------------
def run_fi(a, tests, build, resdir):
    p("[FI] compiling with -d SCRV_FI")
    viv = Vivado(a.vivado, os.path.join(build, "xsim_fi"))
    viv.compile(defines=["SCRV_FI"])
    viv.elab("tb_soc")
    outdir = os.path.join(build, "xsim_fi", "out")
    os.makedirs(outdir, exist_ok=True)
    by_name = {t["name"]: t for t in tests}
    summary = []
    per_site = {}
    for w in FI_WORKLOADS:
        t = by_name[w]
        maxc = 4 * t["iss_state"]["instret"] + 2000
        lst = os.path.join(build, "xsim_fi", f"fi_{w}.lst")
        with open(lst, "w") as f:
            f.write(f"{w} {fwd(t['imem'])} {fwd(t['dmem'])} {maxc}\n")
        p(f"[FI] {w}: 1 golden + 256 stuck-at runs")
        viv.sim("tb_soc", [f"TESTLIST={fwd(lst)}", f"OUTDIR={fwd(outdir)}", "FI"])
        with open(os.path.join(outdir, f"fi_{w}.csv")) as f:
            runs = list(csv.DictReader(f))
        gold = next(r for r in runs if r["site"] == "-1")
        if gold["sig"] != f"{t['iss_state']['sig']:08x}":
            p(f"[FI] WARNING: golden signature {gold['sig']} != ISS {t['iss_state']['sig']:08x}")
        n = vis = sw = hw = hw_only = sw_only = masked = alias = 0
        for r in runs:
            if r["site"] == "-1":
                continue
            n += 1
            visible = r["tdig"] != gold["tdig"]               # architectural effect (ground truth)
            sw_det = not (r["end"] == "TOHOST" and r["tohost"] == "00000001")
            hw_det = r["sig"] != gold["sig"]
            vis += visible
            sw += sw_det
            hw += hw_det
            hw_only += hw_det and not sw_det
            sw_only += sw_det and not hw_det
            masked += not visible
            alias += visible and not hw_det
            s = per_site.setdefault((w, int(r["site"])), [0, 0, 0, 0])
            s[0] += 1
            s[1] += visible
            s[2] += sw_det
            s[3] += hw_det
        summary.append((w, n, vis, sw, hw, hw_only, sw_only, masked, alias, gold))

    md = ["# Fault-injection campaign: Retirement Signature Unit vs. software self-check\n",
          "Every workload is run once fault-free (golden), then once for each of 256 permanent",
          "stuck-at faults (4 datapath sites x 32 bits x {SA0, SA1}), injected with the",
          "`SCRV_FI` hooks in `scrv_core.sv`. For each faulty run the testbench records:\n",
          "* **SW verdict**: the program's own self-check (TOHOST = 1, otherwise detected, including hangs and crashes)",
          "* **HW signature**: the on-chip MISR signature compared with the golden signature",
          "* **Ground truth**: an independent 64-bit FNV-1a digest of the complete commit trace,",
          "  computed by the testbench (a different hash family from the MISR). A fault is",
          "  *architecturally visible* if this digest differs from the golden run.\n",
          "## Summary\n",
          "| Workload | Faults | Visible | Detected by SW self-check | Detected by HW signature | "
          "Signature-only (silent to SW) | Masked (no effect) | Visible but missed by signature |",
          "|---|---|---|---|---|---|---|---|"]
    T = [0] * 8
    for (w, n, vis, sw, hw, hw_only, sw_only, masked, alias, gold) in summary:
        md.append(f"| `{w}` | {n} | {vis} | {sw} ({100.0 * sw / n:.1f} %) | {hw} ({100.0 * hw / n:.1f} %) | "
                  f"{hw_only} | {masked} | {alias} |")
        for i, v in enumerate((n, vis, sw, hw, hw_only, sw_only, masked, alias)):
            T[i] += v
    md.append(f"| **total** | {T[0]} | {T[1]} | {T[2]} ({100.0 * T[2] / T[0]:.1f} %) | "
              f"{T[3]} ({100.0 * T[3] / T[0]:.1f} %) | {T[4]} | {T[6]} | {T[7]} |\n")
    md.append(f"* Coverage of **visible** faults: SW self-check {100.0 * T[2] / max(1, T[1]):.1f} %, "
              f"HW signature {100.0 * (T[1] - T[7]) / max(1, T[1]):.1f} %.")
    md.append(f"* Faults that corrupted execution but still produced a PASS verdict (silent data corruption) "
              f"and were caught only by the signature: **{T[4]}**.\n")
    md.append("## Per site\n")
    md.append("| Workload | Site | Faults | Visible | SW detected | HW detected |\n|---|---|---|---|---|---|")
    for (w, site), (n, vis, sw, hw) in sorted(per_site.items()):
        md.append(f"| `{w}` | {FI_SITES[site]} | {n} | {vis} | {sw} | {hw} |")
    text = "\n".join(md) + "\n"
    with open(os.path.join(resdir, "fault_injection.md"), "w") as f:
        f.write(text)
    p(f"[FI] visible={T[1]}/{T[0]}  SW-detected={T[2]}  HW-signature-detected={T[3]}  "
      f"signature-only={T[4]}  missed-visible={T[7]}")
    return text


if __name__ == "__main__":
    sys.exit(main())
