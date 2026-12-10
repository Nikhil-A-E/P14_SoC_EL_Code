# Fault-injection campaign: Retirement Signature Unit vs. software self-check

Every workload is run once fault-free (golden), then once for each of 256 permanent
stuck-at faults (4 datapath sites x 32 bits x {SA0, SA1}), injected with the
`SCRV_FI` hooks in `scrv_core.sv`. For each faulty run the testbench records:

* **SW verdict**: the program's own self-check (TOHOST = 1, otherwise detected, including hangs and crashes)
* **HW signature**: the on-chip MISR signature compared with the golden signature
* **Ground truth**: an independent 64-bit FNV-1a digest of the complete commit trace,
  computed by the testbench (a different hash family from the MISR). A fault is
  *architecturally visible* if this digest differs from the golden run.

## Summary

| Workload | Faults | Visible | Detected by SW self-check | Detected by HW signature | Signature-only (silent to SW) | Masked (no effect) | Visible but missed by signature |
|---|---|---|---|---|---|---|---|
| `a01_fibonacci` | 256 | 225 | 223 (87.1 %) | 225 (87.9 %) | 2 | 31 | 0 |
| `a02_bubble_sort` | 256 | 256 | 254 (99.2 %) | 256 (100.0 %) | 2 | 0 | 0 |
| `a03_soft_muldiv` | 256 | 192 | 188 (73.4 %) | 192 (75.0 %) | 4 | 64 | 0 |
| `a04_crc32` | 256 | 223 | 220 (85.9 %) | 223 (87.1 %) | 3 | 33 | 0 |
| **total** | 1024 | 896 | 885 (86.4 %) | 896 (87.5 %) | 11 | 128 | 0 |

* Coverage of **visible** faults: SW self-check 98.8 %, HW signature 100.0 %.
* Faults that corrupted execution but still produced a PASS verdict (silent data corruption) and were caught only by the signature: **11**.

## Per site

| Workload | Site | Faults | Visible | SW detected | HW detected |
|---|---|---|---|---|---|
| `a01_fibonacci` | ALU result | 64 | 64 | 64 | 64 |
| `a01_fibonacci` | RS1 read port | 64 | 64 | 64 | 64 |
| `a01_fibonacci` | RS2 read port | 64 | 49 | 47 | 49 |
| `a01_fibonacci` | load data | 64 | 48 | 48 | 48 |
| `a02_bubble_sort` | ALU result | 64 | 64 | 63 | 64 |
| `a02_bubble_sort` | RS1 read port | 64 | 64 | 63 | 64 |
| `a02_bubble_sort` | RS2 read port | 64 | 64 | 64 | 64 |
| `a02_bubble_sort` | load data | 64 | 64 | 64 | 64 |
| `a03_soft_muldiv` | ALU result | 64 | 64 | 62 | 64 |
| `a03_soft_muldiv` | RS1 read port | 64 | 64 | 62 | 64 |
| `a03_soft_muldiv` | RS2 read port | 64 | 64 | 64 | 64 |
| `a03_soft_muldiv` | load data | 64 | 0 | 0 | 0 |
| `a04_crc32` | ALU result | 64 | 64 | 63 | 64 |
| `a04_crc32` | RS1 read port | 64 | 64 | 63 | 64 |
| `a04_crc32` | RS2 read port | 64 | 57 | 56 | 57 |
| `a04_crc32` | load data | 64 | 38 | 38 | 38 |
