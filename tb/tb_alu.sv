// ============================================================================
// tb_alu.sv  -  Directed unit testbench for scrv_alu
// ----------------------------------------------------------------------------
// Crosses 16 corner-case operands (0, +-1, INT_MIN/MAX, alternating bits,
// half-word masks, shift-boundary values ...) for all 10 ALU operations, plus
// a sweep of all 32 shift amounts.  The reference model is written with plain
// SystemVerilog operators (independent of the RTL's shared adder / bit-reversed
// shifter structure).  Branch flags eq/lt/ltu are checked in SUB mode.
// ============================================================================
`timescale 1ns/1ps

module tb_alu;
  import scrv_pkg::*;

  logic [3:0]  op;
  logic [31:0] a, b, y;
  logic        eq, lt, ltu;

  scrv_alu dut (.op(op), .a(a), .b(b), .y(y), .eq(eq), .lt(lt), .ltu(ltu));

  int unsigned n_pass = 0, n_fail = 0;

  localparam logic [31:0] VALS [16] = '{
    32'h0000_0000, 32'h0000_0001, 32'h0000_0002, 32'hFFFF_FFFF,
    32'h7FFF_FFFF, 32'h8000_0000, 32'h8000_0001, 32'h5555_5555,
    32'hAAAA_AAAA, 32'h0000_FFFF, 32'hFFFF_0000, 32'h0000_001F,
    32'h0000_0020, 32'h1234_5678, 32'hFEDC_BA98, 32'hFFFF_FFFE
  };

  localparam logic [3:0] OPS [10] = '{
    ALU_ADD, ALU_SUB, ALU_SLL, ALU_SLT, ALU_SLTU,
    ALU_XOR, ALU_SRL, ALU_SRA, ALU_OR,  ALU_AND
  };

  function automatic logic [31:0] ref_alu(input logic [3:0] o, input logic [31:0] x, input logic [31:0] z);
    case (o)
      ALU_ADD:  return x + z;
      ALU_SUB:  return x - z;
      ALU_SLL:  return x << z[4:0];
      ALU_SLT:  return ($signed(x) < $signed(z)) ? 32'd1 : 32'd0;
      ALU_SLTU: return (x < z) ? 32'd1 : 32'd0;
      ALU_XOR:  return x ^ z;
      ALU_SRL:  return x >> z[4:0];
      ALU_SRA:  return $signed(x) >>> z[4:0];
      ALU_OR:   return x | z;
      ALU_AND:  return x & z;
      default:  return 32'd0;
    endcase
  endfunction

  task automatic check(input logic [3:0] o, input logic [31:0] x, input logic [31:0] z);
    logic [31:0] exp;
    op = o; a = x; b = z;
    #1;
    exp = ref_alu(o, x, z);
    if (y !== exp) begin
      n_fail++;
      if (n_fail <= 20) $display("[TB_ALU] FAIL op=%0d a=%08x b=%08x y=%08x exp=%08x", o, x, z, y, exp);
    end else n_pass++;
    if (o == ALU_SUB) begin
      if (eq !== (x == z) || lt !== ($signed(x) < $signed(z)) || ltu !== (x < z)) begin
        n_fail++;
        if (n_fail <= 20) $display("[TB_ALU] FAIL flags a=%08x b=%08x eq=%b lt=%b ltu=%b", x, z, eq, lt, ltu);
      end else n_pass++;
    end
  endtask

  initial begin
    // 1) corner-value cross product for every operation
    foreach (OPS[k])
      foreach (VALS[i])
        foreach (VALS[j])
          check(OPS[k], VALS[i], VALS[j]);

    // 2) full shift-amount sweep (also checks that only b[4:0] is used)
    for (int s = 0; s < 64; s++) begin
      check(ALU_SLL, 32'h8000_0001, s);
      check(ALU_SRL, 32'h8000_0001, s);
      check(ALU_SRA, 32'h8000_0001, s);
      check(ALU_SRA, 32'h7F0F_0F0F, s);
    end

    // 3) carry-chain / overflow edge cases
    check(ALU_ADD, 32'hFFFF_FFFF, 32'h0000_0001);
    check(ALU_ADD, 32'h7FFF_FFFF, 32'h0000_0001);
    check(ALU_SUB, 32'h8000_0000, 32'h0000_0001);
    check(ALU_SUB, 32'h0000_0000, 32'h8000_0000);
    check(ALU_SLT, 32'h8000_0000, 32'h7FFF_FFFF);
    check(ALU_SLTU,32'h8000_0000, 32'h7FFF_FFFF);

    $display("[TB_ALU] RESULT checks=%0d pass=%0d fail=%0d", n_pass + n_fail, n_pass, n_fail);
    $finish;
  end

endmodule
