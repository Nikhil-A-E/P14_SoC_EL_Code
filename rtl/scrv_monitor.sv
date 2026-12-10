// ============================================================================
// scrv_monitor.sv  -  NOVEL FACTOR: on-chip self-check monitor
// ----------------------------------------------------------------------------
// Two small blocks that watch the core's retirement (commit) stream:
//
//  1. Retirement Signature Unit (RSU)
//     A 32-bit MISR (multiple-input signature register) that folds a digest of
//     every retired instruction - its PC, encoding, register write-back value
//     and store address/data - into one signature.  After a test program has
//     run, a single 32-bit word tells whether the whole architectural execution
//     matched a golden model.  This allows in-field / on-FPGA self-test without
//     dumping memory or registers.  Aliasing probability is about 2^-32.
//
//        sig' = {sig[30:0], sig[31]^sig[21]^sig[1]^sig[0]}  XOR  din
//        din  = instr ^ rotl16(pc)
//             ^ (rd written ? rd_value : 0)
//             ^ (store      ? addr ^ rotl8(store_value) : 0)
//     (polynomial x^32 + x^22 + x^2 + x + 1, a maximal-length LFSR)
//
//  2. Instruction Coverage Monitor (ICM)
//     A 40-bit "seen" bitmap (one bit per supported instruction), a retired-
//     instruction counter, and a hardware popcount.  Software (or the
//     testbench) can read how much of the implemented ISA a program really
//     exercised, measured in the silicon itself.
//
// All registers are memory-mapped at 0xFFFF_FF00 (see scrv_pkg).  Reads return
// the value *before* the reading instruction is folded in.  A SW to MON_SIG
// re-seeds the signature (the store itself is not folded).
// ============================================================================
module scrv_monitor
  import scrv_pkg::*;
(
  input  logic                 clk,
  input  logic                 rst,

  // commit stream
  input  logic                 retire,
  input  logic [5:0]           id,
  input  logic [31:0]          pc,
  input  logic [31:0]          instr,
  input  logic                 wb_en,       // a GPR (rd != x0) is written
  input  logic [31:0]          wb_data,
  input  logic                 st_en,       // a store retires
  input  logic [31:0]          st_addr,
  input  logic [31:0]          st_val,      // rs2 masked to the access size

  // memory-mapped access
  input  logic                 sig_wr,      // SW to MON_SIG
  input  logic [31:0]          sig_wdata,
  input  logic [2:0]           rd_sel,      // register offset addr[4:2]
  output logic [31:0]          rdata,

  // raw state (for debug / testbench)
  output logic [31:0]          sig,
  output logic [31:0]          instret,
  output logic [NUM_INSTR-1:0] cov
);

  // ---------------- retirement digest ----------------
  logic [31:0] din, sig_fold;
  logic        fb;

  assign din = instr
             ^ {pc[15:0], pc[31:16]}
             ^ (wb_en ? wb_data : 32'h0)
             ^ (st_en ? (st_addr ^ {st_val[23:0], st_val[31:24]}) : 32'h0);

  assign fb       = sig[31] ^ sig[21] ^ sig[1] ^ sig[0];
  assign sig_fold = {sig[30:0], fb} ^ din;

  // ---------------- state ----------------
  always_ff @(posedge clk) begin
    if (rst) begin
      sig     <= 32'h0;
      instret <= 32'h0;
      cov     <= '0;
    end else if (retire) begin
      sig     <= sig_wr ? sig_wdata : sig_fold;
      instret <= instret + 32'd1;
      cov     <= cov | ({{(NUM_INSTR-1){1'b0}}, 1'b1} << id);
    end
  end

  // ---------------- hardware popcount ----------------
  logic [15:0] cov_cnt;
  always_comb begin
    cov_cnt = 16'd0;
    for (int i = 0; i < NUM_INSTR; i++) cov_cnt = cov_cnt + {15'd0, cov[i]};
  end

  // ---------------- read mux ----------------
  always_comb begin
    case (rd_sel)
      MON_SIG:     rdata = sig;
      MON_INSTRET: rdata = instret;
      MON_COV_LO:  rdata = cov[31:0];
      MON_COV_HI:  rdata = {{(64-NUM_INSTR){1'b0}}, cov[NUM_INSTR-1:32]};
      MON_COV_CNT: rdata = {16'(NUM_INSTR), cov_cnt};
      MON_ID:      rdata = MON_ID_VALUE;
      default:     rdata = 32'h0;
    endcase
  end

endmodule
