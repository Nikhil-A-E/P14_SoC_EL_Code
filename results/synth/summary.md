# SCRV synthesis / implementation summary

Vivado 2025.2, part `xc7a35tcpg236-1`, clock constraint 10.0 ns (100 MHz target).

## A) Core area - out-of-context synthesis

| Configuration | LUTs | LUT as logic | LUT as memory (RF) | FFs | CARRY4 | F7 mux | DSP | BRAM |
|---|---|---|---|---|---|---|---|---|
| scrv_core MON_EN=0 | 755 | 707 | 48 | 35 | 28 | 0 | 0 | 0 |
| scrv_core MON_EN=1 | 999 | 951 | 48 | 139 | 36 | 0 | 0 | 0 |

Self-check monitor (RSU + ICM) overhead: **+244 LUTs (32.3 %), +104 FFs**.

### Per-block breakdown (MON_EN=1, hierarchy preserved: -flatten_hierarchy none)

| Block | Total LUTs | Logic LUTs | LUTRAMs | FFs |
|---|---|---|---|---|
| u_dec (decoder + imm gen) | 101 | 101 | 0 | 0 |
| u_rf (register file) | 113 | 65 | 48 | 0 |
| u_alu (ALU) | 269 | 269 | 0 | 0 |
| u_mon (RSU + ICM, novel) | 197 | 197 | 0 | 104 |
| scrv_core total | 1036 | 988 | 48 | 139 |

The remainder of the core total is datapath glue in scrv_core itself (PC logic, branch/target adders, LSU alignment, write-back mux).

## B) SoC timing - core + 4 KB IMEM + 4 KB DMEM (distributed RAM), placed and routed

| Configuration | Total LUTs | Core LUTs | FFs | WNS post-synth (ns) | Fmax post-synth (MHz) | WNS post-route (ns) | **Fmax post-route (MHz)** | Logic levels | Path delay (ns) |
|---|---|---|---|---|---|---|---|---|---|
| scrv_soc MON_EN=0 | 2235 | 1011 | 152 | -8.689 | 53.5 | -8.567 | **53.9** | 18 | 18.173 |
| scrv_soc MON_EN=1 | 2597 | 1373 | 273 | -9.802 | 50.5 | -9.498 | **51.3** | 21 | 19.275 |

* MON_EN=0 critical path: `u_core/pc_q_reg[2]_replica_5/C` -> `u_core/u_rf/regs_reg_r1_0_31_0_5/RAMA_D1/I`
* MON_EN=1 critical path: `u_core/pc_q_reg[2]_replica_7/C` -> `u_core/u_rf/regs_reg_r1_0_31_12_17/RAMB/I`

Fmax = 1000 / (T_clk - WNS). Full reports are in this folder (`*_route_timing.rpt`, `*_critical_path.rpt`, `*_power.rpt`).
