# SCRV regression report

Generated 2026-12-10 10:11 by `tools/run_regression.py` (simulator: Vivado xsim, `C:\AMDDesignTools\2025.2\Vivado\bin`).

## Summary

| Metric | Value |
|---|---|
| Program-level tests passed | **30 / 30  (100.0 %)** |
| Unit-testbench checks passed | **3478 / 3478  (100.0 %)** |
| Instruction coverage (hardware ICM, union) | **40 / 40  (100.0 %)** |
| Instruction coverage, directed tests only (no random) | 40 / 40  (100.0 %) |
| Retired instructions compared against the ISS | 9656 |
| RTL-vs-ISS commit-trace matches | 30 / 30 |
| Hardware signature == ISS signature | 30 / 30 |

## Unit testbenches

| Testbench | Checks | Pass | Fail |
|---|---|---|---|
| `tb_alu` | 3080 | 3080 | 0 |
| `tb_regfile` | 191 | 191 | 0 |
| `tb_decoder` | 207 | 207 | 0 |

## Program-level tests (tb_soc)

| Test | Kind | Instret | End | Verdict | HW signature | ISS signature | Cov | Result |
|---|---|---|---|---|---|---|---|---|
| `a01_fibonacci` | application | 311 | TOHOST | TOHOST=00000001 | `44e38ac4` | `44e38ac4` | 8 | PASS |
| `a02_bubble_sort` | application | 1140 | TOHOST | TOHOST=00000001 | `7317ad8e` | `7317ad8e` | 10 | PASS |
| `a03_soft_muldiv` | application | 1058 | TOHOST | TOHOST=00000001 | `46f69a5c` | `46f69a5c` | 15 | PASS |
| `a04_crc32` | application | 999 | TOHOST | TOHOST=00000001 | `d06bea9f` | `d06bea9f` | 13 | PASS |
| `e01_illegal` | directed | 3 | HALT | halt=ILLEGAL | `00b51968` | `00b51968` | 2 | PASS |
| `e02_csr` | directed | 1 | HALT | halt=ILLEGAL | `00500516` | `00500516` | 1 | PASS |
| `e03_misaligned_ld` | directed | 3 | HALT | halt=MISALIGN | `0ec58e97` | `0ec58e97` | 3 | PASS |
| `e04_misaligned_st` | directed | 3 | HALT | halt=MISALIGN | `ff24bad9` | `ff24bad9` | 3 | PASS |
| `e05_misaligned_jmp` | directed | 4 | HALT | halt=MISALIGN | `282b8b63` | `282b8b63` | 2 | PASS |
| `e06_ecall` | directed | 2 | HALT | halt=ENV | `05440a01` | `05440a01` | 2 | PASS |
| `e07_ebreak` | directed | 3 | HALT | halt=ENV | `1530148e` | `1530148e` | 3 | PASS |
| `t01_lui_auipc` | directed | 55 | TOHOST | TOHOST=00000001 | `ad081b3b` | `ad081b3b` | 8 | PASS |
| `t02_alu_reg` | directed | 581 | TOHOST | TOHOST=00000001 | `a311416b` | `a311416b` | 15 | PASS |
| `t03_alu_imm` | directed | 410 | TOHOST | TOHOST=00000001 | `a5f46dc6` | `a5f46dc6` | 13 | PASS |
| `t04_branch` | directed | 278 | TOHOST | TOHOST=00000001 | `c0deab75` | `c0deab75` | 11 | PASS |
| `t05_jal_jalr` | directed | 98 | TOHOST | TOHOST=00000001 | `aca6baae` | `aca6baae` | 8 | PASS |
| `t06_load` | directed | 238 | TOHOST | TOHOST=00000001 | `f669d3d5` | `f669d3d5` | 11 | PASS |
| `t07_store` | directed | 151 | TOHOST | TOHOST=00000001 | `115d3edb` | `115d3edb` | 13 | PASS |
| `t08_misc` | directed | 156 | TOHOST | TOHOST=00000001 | `4e5752d4` | `4e5752d4` | 8 | PASS |
| `t09_monitor` | directed | 109 | TOHOST | TOHOST=00000001 | `d49cbbe4` | `d49cbbe4` | 16 | PASS |
| `r001_random` | random | 401 | TOHOST | TOHOST=00000001 | `1e12a7e4` | `1e12a7e4` | 38 | PASS |
| `r002_random` | random | 406 | TOHOST | TOHOST=00000001 | `e83cac8c` | `e83cac8c` | 38 | PASS |
| `r003_random` | random | 400 | TOHOST | TOHOST=00000001 | `f54c645c` | `f54c645c` | 38 | PASS |
| `r004_random` | random | 403 | TOHOST | TOHOST=00000001 | `a74a8f0e` | `a74a8f0e` | 38 | PASS |
| `r005_random` | random | 403 | TOHOST | TOHOST=00000001 | `e0b1bab4` | `e0b1bab4` | 38 | PASS |
| `r006_random` | random | 414 | TOHOST | TOHOST=00000001 | `ba9a8899` | `ba9a8899` | 38 | PASS |
| `r007_random` | random | 418 | TOHOST | TOHOST=00000001 | `6ed648c0` | `6ed648c0` | 38 | PASS |
| `r008_random` | random | 402 | TOHOST | TOHOST=00000001 | `4188968c` | `4188968c` | 38 | PASS |
| `r009_random` | random | 394 | TOHOST | TOHOST=00000001 | `f8b1a5d1` | `f8b1a5d1` | 38 | PASS |
| `r010_random` | random | 412 | TOHOST | TOHOST=00000001 | `c3f28e13` | `c3f28e13` | 38 | PASS |

## Per-instruction coverage (retire counts over the whole regression)

| Instruction | Retired | | Instruction | Retired |
|---|---|---|---|---|
| `lui` | 795 | | `sltiu` | 74 |
| `auipc` | 67 | | `xori` | 95 |
| `jal` | 175 | | `ori` | 120 |
| `jalr` | 139 | | `andi` | 300 |
| `beq` | 297 | | `slli` | 353 |
| `bne` | 836 | | `srli` | 361 |
| `blt` | 117 | | `srai` | 101 |
| `bge` | 187 | | `add` | 274 |
| `bltu` | 153 | | `sub` | 129 |
| `bgeu` | 78 | | `sll` | 106 |
| `lb` | 82 | | `slt` | 126 |
| `lh` | 81 | | `sltu` | 105 |
| `lw` | 479 | | `xor` | 175 |
| `lbu` | 114 | | `srl` | 105 |
| `lhu` | 87 | | `sra` | 96 |
| `sb` | 123 | | `or` | 161 |
| `sh` | 122 | | `and` | 126 |
| `sw` | 303 | | `fence` | 30 |
| `addi` | 2500 | | `ecall` | 1 |
| `slti` | 82 | | `ebreak` | 1 |

Instructions never retired: none

## Fault-injection campaign

See [fault_injection.md](fault_injection.md).



| Workload | Faults | Visible | Detected by SW self-check | Detected by HW signature | Signature-only (silent to SW) | Masked (no effect) | Visible but missed by signature |
|---|---|---|---|---|---|---|---|
| `a01_fibonacci` | 256 | 225 | 223 (87.1 %) | 225 (87.9 %) | 2 | 31 | 0 |
| `a02_bubble_sort` | 256 | 256 | 254 (99.2 %) | 256 (100.0 %) | 2 | 0 | 0 |
| `a03_soft_muldiv` | 256 | 192 | 188 (73.4 %) | 192 (75.0 %) | 4 | 64 | 0 |
| `a04_crc32` | 256 | 223 | 220 (85.9 %) | 223 (87.1 %) | 3 | 33 | 0 |
| **total** | 1024 | 896 | 885 (86.4 %) | 896 (87.5 %) | 11 | 128 | 0 |

* Coverage of **visible** faults: SW self-check 98.8 %, HW signature 100.0 %.
* Faults that corrupted execution but still produced a PASS verdict (silent data corruption) and were caught only by the signature: **11**.


