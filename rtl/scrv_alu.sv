// ============================================================================
// scrv_alu.sv  -  32-bit integer ALU
// ----------------------------------------------------------------------------
// Area-conscious structure:
//   * one shared adder/subtractor serves ADD, SUB, SLT, SLTU and the branch
//     comparisons (lt / ltu flags)
//   * one shared right-shifter serves SRL, SRA and SLL (SLL is done by
//     bit-reversing the operand, shifting right, and reversing back)
// ============================================================================
module scrv_alu
  import scrv_pkg::*;
(
  input  logic [3:0]  op,
  input  logic [31:0] a,
  input  logic [31:0] b,
  output logic [31:0] y,
  output logic        eq,    // a == b
  output logic        lt,    // signed   a < b   (valid when op is SUB/SLT/SLTU)
  output logic        ltu    // unsigned a < b   (valid when op is SUB/SLT/SLTU)
);

  function automatic logic [31:0] bitrev(input logic [31:0] v);
    for (int i = 0; i < 32; i++) bitrev[i] = v[31-i];
  endfunction

  // ---------------- shared adder / subtractor ----------------
  logic        do_sub;
  logic [32:0] sum;          // {carry, result}

  assign do_sub = (op == ALU_SUB) || (op == ALU_SLT) || (op == ALU_SLTU);
  assign sum    = {1'b0, a} + {1'b0, (do_sub ? ~b : b)} + {32'b0, do_sub};

  // For a subtraction a + ~b + 1, carry-out = 1  <=>  a >= b (unsigned)
  assign ltu = ~sum[32];
  assign lt  = (a[31] ^ b[31]) ? a[31] : sum[31];
  assign eq  = (a == b);

  // ---------------- shared shifter ----------------
  logic        sh_left;
  logic [31:0] sh_in;
  logic [32:0] sh_ext;
  logic [32:0] sh_res;
  logic [31:0] sh_out;

  assign sh_left = (op == ALU_SLL);
  assign sh_in   = sh_left ? bitrev(a) : a;
  assign sh_ext  = {(op == ALU_SRA) & a[31], sh_in};
  assign sh_res  = $unsigned($signed(sh_ext) >>> b[4:0]);
  assign sh_out  = sh_left ? bitrev(sh_res[31:0]) : sh_res[31:0];

  // ---------------- result mux ----------------
  always_comb begin
    case (op)
      ALU_ADD, ALU_SUB:          y = sum[31:0];
      ALU_SLT:                   y = {31'b0, lt};
      ALU_SLTU:                  y = {31'b0, ltu};
      ALU_XOR:                   y = a ^ b;
      ALU_OR:                    y = a | b;
      ALU_AND:                   y = a & b;
      ALU_SLL, ALU_SRL, ALU_SRA: y = sh_out;
      default:                   y = 32'b0;
    endcase
  end

endmodule
