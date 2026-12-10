#!/usr/bin/env python3
"""Build P14_SoC_EL_Code.zip and P14_SoC_EL_Data.zip in submission/.

Run after tools/run_regression.py --fi, tools/plot_waves.py and synth/synth.tcl.
"""
import glob
import os
import zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "submission")


def code_zip():
    path = os.path.join(OUT, "P14_SoC_EL_Code.zip")
    top = "P14_SoC_EL_Code"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(ROOT, "README.md"), top + "/README.md")
        for d, pat in [("rtl", "*.sv"), ("tb", "*.sv"), ("constraints", "*.xdc"),
                       ("sw", "*.inc"), ("sw/tests", "*.S"), ("tools", "*.py"), ("tools/ppt", "*.py"),
                       ("synth", "*.tcl"), ("sim", "*.tcl"), ("sim", "*.lst"),
                       ("paper", "*.tex"), ("paper", "*.cls"), ("paper", "*.sty"),
                       ("paper", "*.bst"), ("paper", "*.fd"), ("paper", "*.png"),
                       ("paper", "t1-*"), ("paper/figs", "*.png")]:
            for f in sorted(glob.glob(os.path.join(ROOT, d, pat))):
                z.write(f, "/".join([top, d, os.path.basename(f)]))
    return path


def data_zip():
    path = os.path.join(OUT, "P14_SoC_EL_Data.zip")
    top = "P14_SoC_EL_Data"
    groups = [
        ("submission/DATA_SOURCES.txt", ""),
        ("sw/tests/*.S", "test_vectors/programs"),
        ("build/sw/r*_random.S", "test_vectors/random"),
        ("build/sw/*.hex", "test_vectors/hex"),
        ("build/sw/*.lst", "test_vectors/hex"),
        ("build/xsim/out/*", "simulation/traces"),
        ("build/xsim/x*_tb_*.log", "simulation/logs"),
        ("build/xsim/xvlog.log", "simulation/logs"),
        ("build/xsim/tests.lst", "simulation/logs"),
        ("results/regression_console.log", "simulation/logs"),
        ("build/xsim_fi/out/*.csv", "fault_injection"),
        ("build/xsim_fi/xsim_tb_soc.log", "fault_injection/logs"),
        ("build/xsim_fi/xelab_tb_soc.log", "fault_injection/logs"),
        ("build/xsim_wave/*.vcd", "waveforms"),
        ("docs/waveforms/*.png", "waveforms"),
        ("results/regression.md", "reports"),
        ("results/regression.csv", "reports"),
        ("results/fault_injection.md", "reports"),
        ("results/synth/*", "reports/synth"),
    ]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for pat, dst in groups:
            files = sorted(glob.glob(os.path.join(ROOT, pat)))
            assert files, "nothing matches " + pat
            for f in files:
                z.write(f, "/".join(p for p in [top, dst, os.path.basename(f)] if p))
        log = os.path.join(ROOT, "build", "vivado", "synth.log")
        z.write(log, top + "/reports/vivado_synth.log")
    return path


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for p in (code_zip(), data_zip()):
        with zipfile.ZipFile(p) as z:
            n = len(z.namelist())
        print("%s  %d files  %.1f KB" % (p, n, os.path.getsize(p) / 1024))
