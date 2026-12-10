# SCRV — RTL Design and Simulation of a Simple RISC-V Instruction-Subset Processor

**Project P14 · Core SoC design.** Built in SystemVerilog, verified with directed testbenches in Vivado xsim, and synthesized and implemented with Vivado 2025.2.

Repository: <https://github.com/Nikhil-A-E/P14_SoC_EL_Code>

Course: System on Chip Design (EC374TFD), Experiential Learning. Team (Department of ECE, RV College of Engineering): Nikhil A E (1RV23EC089, team leader), Poornachandra B R (1RV23EC095), Manaswi (1RV23EC075). Guide: Dr. Sowmya K B, Assistant Professor, Department of ECE, RVCE.

**SCRV** stands for *Self-Checking RISC-V*. It is a single-cycle RV32I-subset core with a small novel feature: an **on-chip self-check monitor**. The monitor folds every retired instruction into a 32-bit MISR signature and keeps a hardware instruction-coverage bitmap. Software, an FPGA test or a field test can then read one word to learn whether a program executed exactly as the golden model predicts, and how much of the ISA the program actually exercised.

---

## 1. Results at a glance

| Metric (asked for in the brief) | Result |
|---|---|
| **Simulation pass rate**, program-level (directed + application + random) | **30 / 30 (100 %)**, with every retired instruction compared against a golden ISS |
| **Simulation pass rate**, unit testbenches (ALU, register file, decoder) | **3478 / 3478 checks (100 %)** |
| **Supported-instruction coverage**, measured by the on-chip coverage monitor | **40 / 40 (100 %)**, reached by the directed tests alone |
| **Synthesis area** (Artix-7 `xc7a35t`, core only) | **755 LUTs + 35 FFs** without the monitor; **999 LUTs + 139 FFs** with it. The register file uses 48 LUT-RAMs; no DSP or BRAM. |
| **Timing** (post place-and-route, core + 4 KB IMEM + 4 KB DMEM) | **Fmax 53.9 MHz** without the monitor, **51.3 MHz** with it |
| Novel factor: fault-injection detection (1024 stuck-at faults) | Signature caught **100 %** of the architecturally visible faults; software self-checks caught 98.8 %. **11 silent data corruptions** were caught only by the signature. |

Full reports:
- [results/regression.md](results/regression.md): every test, every signature, per-instruction retire counts
- [results/fault_injection.md](results/fault_injection.md): fault-injection campaign, per workload and per site
- [results/synth/summary.md](results/synth/summary.md): area and timing, plus the raw Vivado `.rpt` files

---

## 2. Supported instruction subset (40 instructions)

| Class | Instructions |
|---|---|
| Arithmetic | `add sub addi lui auipc` |
| Logical | `and or xor andi ori xori` |
| Shifts | `sll srl sra slli srli srai` |
| Compare | `slt sltu slti sltiu` |
| Load / store | `lb lh lw lbu lhu sb sh sw` |
| Control flow | `beq bne blt bge bltu bgeu jal jalr` |
| System | `fence` (executes as a NOP), `ecall` / `ebreak` (clean halt) |

This is the whole RV32I unprivileged integer ISA except CSRs (Zicsr) and `fence.i`. There are no traps. An illegal instruction, a misaligned load or store, or a misaligned jump or branch target stops the core with a `halt_cause` code and has **no side effects**. Dedicated tests check this behaviour.

---

## 3. Micro-architecture

```
                 +-------------------------------- scrv_core ------------------------------------+
                 |                                                                                |
   IMEM  <--pc---+-- PC --+--> [ decoder + imm gen ] --rs1/rs2--> [ regfile 32x32 ]               |
 (4 KB)  --instr-+->      |          |  ctrl                          |      ^ wb                  |
                 |        |          v                                v      |                     |
                 |        +-----> [ ALU: shared add/sub + shared shifter ] --+--> addr --> DMEM    |
                 |        |          | eq/lt/ltu                         |        (4 KB @0x10000)  |
                 |   next-PC logic <-+   (branch resolve, jal/jalr)      |   load align/extend     |
                 |                                                       v                         |
                 |   commit port (RVFI-style) ======================> [ scrv_monitor ]  <-- MMIO   |
                 |                                                      RSU: 32-bit MISR          |
                 |                                                      ICM: 40-bit coverage map  |
                 |                                                      instret + popcount         |
                 +--------------------------------------------------------------------------------+
```

* **Single cycle, CPI = 1.** Harvard ports with combinational read; the register file maps onto Xilinx distributed RAM (`RAM32M`).
* **Area-aware ALU.** One adder/subtractor serves ADD/SUB/SLT/SLTU and the branch compares. One right-shifter serves SRL/SRA and also SLL, using a bit-reversal trick.
* **Commit port.** Every retired instruction is exposed (pc, instr, rd/value, memory address/data/strobes, next pc), following the idea of the RISC-V Formal Interface. The testbench and the monitor both consume this port.
* `MON_EN` parameter: `1` includes the self-check monitor, `0` removes it. This is how its cost is measured.

### Memory map

| Address | Region |
|---|---|
| `0x0000_0000 – 0x0000_0FFF` | IMEM (instruction port) |
| `0x0001_0000 – 0x0001_0FFF` | DMEM (byte-addressable) |
| `0xFFFF_FF00` | `MON_SIG`: retirement signature (read; a `sw` re-seeds it) |
| `0xFFFF_FF04` | `MON_INSTRET`: retired-instruction counter |
| `0xFFFF_FF08 / 0C` | `MON_COV_LO / HI`: 40-bit instruction-coverage bitmap |
| `0xFFFF_FF10` | `MON_COV_CNT`: `{40, popcount(bitmap)}` |
| `0xFFFF_FF14` | `MON_ID`: `0x53435256` ("SCRV") |
| `0xFFFF_FFF0` | `TOHOST`: test verdict (1 = pass, `(n<<1)|1` = fail in sub-test n) |

---

## 4. The novel factor: on-chip self-check monitor

**What the research showed.** Small RV32I course cores are verified only in simulation. In-field and fault-tolerant RISC-V work sits at the heavy end. For example, Trikarenos uses triple-core lockstep plus ECC, which roughly triples the core. Software-based self-test (SBST) computes signatures *in software*. FPGA verification frameworks such as Lyra put coverage counters into a *verification harness*, not into the deployed core. We found nothing that adds a cheap retirement-stream signature plus instruction-coverage counters to a tiny teaching core.

**What SCRV adds** (`rtl/scrv_monitor.sv`):

1. **Retirement Signature Unit (RSU).** A 32-bit MISR, polynomial x³² + x²² + x² + x + 1. On every retired instruction it folds in
   `din = instr ^ rotl16(pc) ^ (rd written ? value : 0) ^ (store ? addr ^ rotl8(data) : 0)`.
   After any program, one 32-bit word tells whether the whole architectural execution matched the golden model (aliasing probability about 2⁻³²). There's no need to dump registers or memory, so the same check works on a real FPGA or in the field.
2. **Instruction Coverage Monitor (ICM).** A 40-bit "seen" bitmap, a retired-instruction counter and a hardware popcount. The brief's "supported instruction coverage" metric is measured **by the hardware itself**.
3. Both are **memory-mapped**, so a program can check itself, as `sw/tests/t09_monitor.S` does. Both can be removed with `MON_EN=0` so their cost can be measured exactly.

**How it was evaluated: fault injection.** Under `` `define SCRV_FI ``, stuck-at hooks are added on the ALU result, both register-file read ports, and the load-data path. Each of 4 application workloads is run with all 256 single stuck-at faults (4 sites × 32 bits × SA0/SA1). That makes 1024 faulty runs. As ground truth, the testbench computes an **independent** 64-bit FNV-1a digest of the full commit trace (a different hash family from the MISR).

| | Count |
|---|---|
| Injected faults | 1024 |
| Architecturally visible (ground truth) | 896 |
| Detected by the programs' own software self-checks | 885 (98.8 % of visible) |
| **Detected by the on-chip signature** | **896 (100 % of visible)** |
| Silent data corruptions (program reported PASS) caught **only** by the signature | **11** |
| Masked (no architectural effect, correctly *not* flagged) | 128 |

---

## 5. Verification methodology

```
 sw/tests/*.S --rvasm.py--> *.hex --+--> rviss.py (golden ISS) -----> expected trace + state --+
                                    |                                                           +--> compare --> results/
                                    +--> Vivado xsim: tb_soc --------> RTL trace + state ------+
 tb_alu / tb_regfile / tb_decoder  (self-checking unit TBs, own SV reference models)
```

There are three independent layers of checking:

1. **Directed unit testbenches** (`tb/`), each with its own reference model written in plain SV operators:
   * `tb_alu`: 16 corner operands crossed for all 10 operations, plus a full shift-amount sweep and the branch flags (3080 checks).
   * `tb_regfile`: x0 hard-wiring, all 31 registers on both ports, write-enable, read-during-write timing (191 checks).
   * `tb_decoder`: all 40 instructions with boundary immediates, golden GNU encodings, and 24 illegal or unsupported encodings (207 checks).
2. **Self-checking directed programs** (`sw/tests/t*.S`, `e*.S`, `a*.S`), in the riscv-tests style. Expected values are written into each test by hand, for example CRC-32("123456789") = `0xCBF43926`, 10! = 3628800, and sorted-array properties. Tests whose names start with `e` check the illegal, misaligned and ECALL/EBREAK halt behaviour.
3. **Lock-step comparison with a golden ISS** (`tools/rviss.py`). It was written from the ISA spec, not from the RTL. Every retired instruction is compared field by field, along with the final GPRs, DMEM, verdict, halt cause, hardware signature, instret and coverage bitmap.

Ten constrained-random programs (`tools/gen_random.py`) add random dependencies, corner operands, forward branches/jumps and random-initialised memory.

**Simulation waveforms.** `tools/plot_waves.py` re-runs four programs in xsim with a VCD dump and draws them as timing diagrams in `docs/waveforms/`:

| Figure | What it shows |
|---|---|
| ![reset and fetch](docs/waveforms/fig1_reset_fetch.png) | Reset releases at 30 ns; one instruction retires per clock; `jal` jumps 0x10 → 0x88 |
| ![byte stores](docs/waveforms/fig2_store_load.png) | Byte strobes 0001 → 1000 for four `sb`; `lw` reads back 0x44332211 |
| ![monitor](docs/waveforms/fig3_monitor.png) | The signature changes every retirement; `sw` re-seeds it, `lw` reads it back |
| ![illegal halt](docs/waveforms/fig4_illegal_halt.png) | The `mul` encoding is not retired; the core halts with cause ILLEGAL |

During development the ISS caught one bug in one of our own tests (`t04_branch`, sub-test 56, a branch that could never be taken). The RTL comparison caught one testbench sampling bug (the first retired instruction wasn't logged). Both are fixed. **No RTL bugs were found in the core.**

---

## 5b. Synthesis and timing (Vivado 2025.2, Artix-7 `xc7a35tcpg236-1`)

**Core area, out-of-context synthesis**

| Configuration | LUTs | LUT-RAM (RF) | FFs | CARRY4 | DSP / BRAM |
|---|---|---|---|---|---|
| `scrv_core` MON_EN=0 | 755 | 48 | 35 | 28 | 0 / 0 |
| `scrv_core` MON_EN=1 | 999 | 48 | 139 | 36 | 0 / 0 |
| **Monitor overhead** | **+244 (+32 %)** | 0 | **+104** | +8 | 0 |

Per block, with hierarchy preserved: decoder 101 LUTs, register file 113, ALU 269, monitor 197 LUTs + 104 FFs. The rest is PC, branch and LSU logic. For comparison, the triple-core lockstep used in fault-tolerant RISC-V designs costs more than 200 % area. This monitor gives a single-word whole-execution check for about one third of a tiny core.

**SoC timing, after place and route** (core + 4 KB IMEM + 4 KB DMEM in distributed RAM)

| Configuration | Total LUTs | FFs | Post-synth Fmax | **Post-route Fmax** | Logic levels |
|---|---|---|---|---|---|
| `scrv_soc` MON_EN=0 | 2235 | 152 | 53.5 MHz | **53.9 MHz** | 18 |
| `scrv_soc` MON_EN=1 | 2597 | 273 | 50.5 MHz | **51.3 MHz** | 21 |

The critical path is the single-cycle loop: `pc_q → IMEM (LUT-RAM) → decode → RF read → ALU → DMEM (LUT-RAM) → load align → RF write`. About 81 % of it is routing delay. The monitor costs about 2.6 MHz (−4.8 %), because the load path gains a monitor read-back mux.

---

## 6. How to run

Requirements: Vivado (tested with 2025.2) and Python 3.8 or newer. No RISC-V GCC is needed, because `tools/rvasm.py` is a self-contained assembler.

```bash
python tools/run_regression.py
```

```bash
python tools/run_regression.py --fi
```

```bash
python tools/plot_waves.py
```

```bash
vivado -mode batch -source synth/synth.tcl
```

```bash
vivado -mode gui -source sim/create_project.tcl
```

* The first command runs everything except fault injection: assemble, ISS, xsim unit and system tests, compare, report.
* `--fi` adds the 1024-run fault-injection campaign (about 30 s).
* `plot_waves.py` redraws the four waveform figures in `docs/waveforms/` (about 15 s).
* `synth.tcl` does the area and timing runs (about 10 min) and writes `results/synth/summary.md`.
* `create_project.tcl` opens a GUI project for waveforms. Run the regression once first; it assembles the programs.

If Vivado is not at `C:\AMDDesignTools\2025.2\Vivado\bin`, pass `--vivado <bin dir>` or set `VIVADO_BIN`. On Windows 11, Smart App Control blocks Vivado's `xelab.exe` and must be off for simulation.

---

## 7. Repository layout

```
rtl/      scrv_pkg  scrv_alu  scrv_regfile  scrv_decoder  scrv_monitor (novel)  scrv_core  scrv_soc
tb/       tb_alu  tb_regfile  tb_decoder  tb_soc (system TB + fault-injection campaign)
sw/       common.inc (test macros)   tests/*.S (9 directed, 7 halt/error, 4 application programs)
tools/    rvasm.py (assembler)  rviss.py (golden ISS)  gen_random.py  run_regression.py  plot_waves.py
synth/    synth.tcl (Vivado non-project area/timing flow)
constraints/ scrv_soc.xdc (100 MHz clock constraint, used by the GUI project; synth.tcl applies the same clock inline)
sim/      create_project.tcl (Vivado GUI project for waveforms)
results/  regression.md/.csv  regression_console.log  fault_injection.md  synth/summary.md + Vivado reports
docs/     SCRV_Project_Report.pdf/.docx (exported report)  waveforms/*.png
paper/    P14_SoC_EL_Paper.tex (IEEE Access template) + figures
```

`build/` is generated by the scripts (assembled hex images, ISS and RTL traces, xsim logs) and is not needed to reproduce the results.

---

## 7b. Data and where it comes from

No external dataset was used. Every input and output was produced inside this project:

| Data | Location | Source |
|---|---|---|
| Directed, error and application test programs | `sw/tests/*.S` | Written by the team; expected values are hand-computed or standard check values (CRC-32 of "123456789" = `0xCBF43926`) |
| Constrained-random test programs | `build/sw/r0*_random.S` | Generated by `tools/gen_random.py` with fixed seeds |
| Memory images (test vectors loaded into IMEM/DMEM) | `build/sw/*.imem.hex`, `*.dmem.hex`, `*.lst` | Produced by `tools/rvasm.py` from the `.S` files |
| Expected traces and final state | produced at run time | `tools/rviss.py` (golden ISS, written from the RISC-V ISA manual) |
| RTL traces and final state | `build/xsim/out/*.trace`, `*.state` | Vivado xsim running `tb/tb_soc.sv` |
| Simulation logs | `build/xsim/*.log`, `results/regression_console.log` | Vivado xvlog / xelab / xsim |
| Fault-injection results | `build/xsim_fi/out/*.csv`, `results/fault_injection.md` | `tools/run_regression.py --fi` |
| Waveforms | `build/xsim_wave/*.vcd`, `docs/waveforms/*.png` | xsim VCD dump, drawn by `tools/plot_waves.py` |
| Synthesis and implementation reports | `results/synth/*.rpt`, `build/vivado/synth.log` | `synth/synth.tcl` in Vivado 2025.2 |

---

## 7c. Tools used

| Tool | Version | Used for |
|---|---|---|
| AMD Vivado: xvlog, xelab, xsim | 2025.2 | Compiling and simulating the RTL and testbenches |
| AMD Vivado synthesis and implementation | 2025.2 | Area, timing and power reports for `xc7a35tcpg236-1` |
| SystemVerilog (IEEE 1800) | n/a | RTL and testbenches |
| Python | 3.10.11 | Assembler, golden ISS, random test generator, regression runner |
| matplotlib (Python library) | 3.10.8 | Waveform figures drawn from the VCD files |
| MiKTeX pdfLaTeX | 25.12 | Building the paper from the IEEE Access LaTeX template |
| Windows 11 Home | 10.0.26200 | Host operating system |

Hardware: none. The design was simulated and synthesized/implemented for the Artix-7 `xc7a35tcpg236-1` part only; it was not run on an FPGA board, and no sensors or instruments were used.

---

## 8. Limitations and possible extensions

* The single-cycle design puts IMEM → decode → ALU → DMEM → write-back in one clock, so Fmax is limited by the memory and routing path. A 2- or 3-stage pipeline (fetch | execute | memory/write-back) would be the next step. The commit port and monitor work unchanged with a pipeline.
* The memories are distributed RAM with asynchronous read. Moving to block RAM needs synchronous-read memories, which in turn needs the pipeline above.
* The MISR can alias with probability about 2⁻³². A 64-bit MISR would reduce that at the cost of 32 more FFs.

## References (background research)

* *risk-five*, a reduced RV32I subset core with ASIC flow: <https://github.com/paulsonkantony/risk-five>
* Bandara et al., *BRISC-V: An Open-Source Architecture Design Space Exploration Toolbox*: <https://arxiv.org/abs/1908.09992>
* Rogenmoser et al., *Trikarenos: A Fault-Tolerant RISC-V-based Microcontroller for CubeSats in 28nm*: <https://arxiv.org/abs/2310.02045>
* *Lyra: A Hardware-Accelerated RISC-V Verification Framework with Generative Model-Based Processor Fuzzing*: <https://arxiv.org/abs/2512.13686>
* *Secure Software/Hardware Hybrid In-Field Testing for System-on-Chip* (MISR time compaction): <https://arxiv.org/abs/2410.05109>
* RISC-V Formal Interface (commit-port idea): <https://github.com/YosysHQ/riscv-formal>
* riscv-tests (TOHOST / test-macro conventions): <https://github.com/riscv-software-src/riscv-tests>
