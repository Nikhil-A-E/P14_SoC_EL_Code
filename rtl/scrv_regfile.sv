// ============================================================================
// scrv_regfile.sv  -  32 x 32-bit register file, 2 async read / 1 sync write
// ----------------------------------------------------------------------------
// x0 is hard-wired to zero (writes ignored, reads forced to 0).
// Async read + sync write maps onto Xilinx distributed RAM (RAM32M).
// Plain "always" (not always_ff) is used for the array so that a testbench
// may re-initialise it hierarchically between back-to-back tests.
// ============================================================================
module scrv_regfile (
  input  logic        clk,
  input  logic [4:0]  ra1,
  input  logic [4:0]  ra2,
  output logic [31:0] rd1,
  output logic [31:0] rd2,
  input  logic        we,
  input  logic [4:0]  wa,
  input  logic [31:0] wd
);

  logic [31:0] regs [0:31];

  initial begin
    for (int i = 0; i < 32; i++) regs[i] = 32'h0;
  end

  always @(posedge clk) begin
    if (we && (wa != 5'd0)) regs[wa] <= wd;
  end

  assign rd1 = (ra1 == 5'd0) ? 32'h0 : regs[ra1];
  assign rd2 = (ra2 == 5'd0) ? 32'h0 : regs[ra2];

endmodule
