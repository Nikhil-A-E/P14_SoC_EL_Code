// ============================================================================
// tb_decoder.sv  -  Directed unit testbench for scrv_decoder
// ----------------------------------------------------------------------------
//  * every one of the 40 supported instructions, encoded by the TB's own
//    field-packing functions, with boundary immediates (0, +max, -min, -1)
//  * golden encodings taken from the GNU toolchain (objdump) for cross-check
//  * 24 illegal / unsupported encodings (M-ext, RV64, CSR, FENCE.I, MRET,
//    reserved funct3/funct7 values ...) must raise `illegal` with no side effects
// ============================================================================
`timescale 1ns/1ps

module tb_decoder;
  import scrv_pkg::*;

  logic [31:0] instr;
  logic [5:0]  id;
  logic        illegal;
  logic [4:0]  rs1, rs2, rd;
  logic [31:0] imm;
  logic [3:0]  alu_op;
  logic [1:0]  a_sel, wb_sel, mem_size;
  logic        b_imm, rf_we, is_load, is_store, mem_unsigned;
  logic        is_branch, is_jal, is_jalr, is_env;
  logic [2:0]  br_funct3;

  scrv_decoder dut (.*);

  int unsigned n_pass = 0, n_fail = 0;
  bit          seen [NUM_INSTR];

  // ---------------- encoders (independent of the RTL) ----------------
  function automatic logic [31:0] R(input logic [6:0] f7, input logic [4:0] r2, r1,
                                    input logic [2:0] f3, input logic [4:0] d, input logic [6:0] op);
    return {f7, r2, r1, f3, d, op};
  endfunction
  function automatic logic [31:0] I(input int im, input logic [4:0] r1, input logic [2:0] f3,
                                    input logic [4:0] d, input logic [6:0] op);
    logic [11:0] v = im[11:0];
    return {v, r1, f3, d, op};
  endfunction
  function automatic logic [31:0] S(input int im, input logic [4:0] r2, r1, input logic [2:0] f3);
    logic [11:0] v = im[11:0];
    return {v[11:5], r2, r1, f3, v[4:0], OP_STORE};
  endfunction
  function automatic logic [31:0] B(input int im, input logic [4:0] r2, r1, input logic [2:0] f3);
    logic [12:0] v = im[12:0];
    return {v[12], v[10:5], r2, r1, f3, v[4:1], v[11], OP_BRANCH};
  endfunction
  function automatic logic [31:0] U(input int im20, input logic [4:0] d, input logic [6:0] op);
    logic [19:0] v = im20[19:0];
    return {v, d, op};
  endfunction
  function automatic logic [31:0] J(input int im, input logic [4:0] d);
    logic [20:0] v = im[20:0];
    return {v[20], v[10:1], v[11], v[19:12], d, OP_JAL};
  endfunction

  // ---------------- checkers ----------------
  task automatic fail(input string msg);
    n_fail++;
    $display("[TB_DEC] FAIL %s  (instr=%08x id=%0d ill=%b imm=%08x)", msg, instr, id, illegal, imm);
  endtask

  // legal instruction: id, register fields, and (optionally) immediate
  task automatic legal(input logic [31:0] ins, input logic [5:0] exp_id,
                       input bit chk_imm, input logic [31:0] exp_imm);
    instr = ins; #1;
    if (illegal)                         fail("unexpected illegal");
    else if (id !== exp_id)              fail($sformatf("id exp %0d", exp_id));
    else if (chk_imm && imm !== exp_imm) fail($sformatf("imm exp %08x", exp_imm));
    else if (rd !== ins[11:7] || rs1 !== ins[19:15] || rs2 !== ins[24:20]) fail("reg fields");
    else begin
      n_pass++;
      seen[exp_id] = 1'b1;
    end
  endtask

  task automatic bad(input logic [31:0] ins, input string what);
    instr = ins; #1;
    if (!illegal) fail({"expected illegal: ", what});
    else if (rf_we || is_load || is_store || is_branch || is_jal || is_jalr || is_env)
      fail({"illegal with side effect: ", what});
    else n_pass++;
  endtask

  // control-signal spot checks
  task automatic ctrl(input logic [31:0] ins, input logic e_we, e_ld, e_st, e_br, e_jal, e_jalr,
                      input logic [1:0] e_wb, input string what);
    instr = ins; #1;
    if ({rf_we, is_load, is_store, is_branch, is_jal, is_jalr} !== {e_we, e_ld, e_st, e_br, e_jal, e_jalr}
        || wb_sel !== e_wb)
      fail({"ctrl ", what});
    else n_pass++;
  endtask

  localparam int IMMS [6] = '{0, 1, 2047, -2048, -1, 1365};

  initial begin
    // ---------------- U / J ----------------
    foreach (IMMS[k]) begin
      legal(U(IMMS[k], 5, OP_LUI),   I_LUI,   1, {IMMS[k][19:0], 12'h0});
      legal(U(IMMS[k], 6, OP_AUIPC), I_AUIPC, 1, {IMMS[k][19:0], 12'h0});
      legal(J(IMMS[k] * 2, 1),       I_JAL,   1, 32'(IMMS[k] * 2));
      legal(I(IMMS[k], 2, 3'b000, 1, OP_JALR), I_JALR, 1, 32'(IMMS[k]));
    end
    legal(J(1048574, 3), I_JAL, 1, 32'd1048574);     // +max
    legal(J(-1048576, 3), I_JAL, 1, 32'hFFF0_0000);  // -min

    // ---------------- branches ----------------
    foreach (IMMS[k]) begin
      legal(B(IMMS[k] * 2, 7, 8, 3'b000), I_BEQ,  1, 32'(IMMS[k] * 2));
      legal(B(IMMS[k] * 2, 7, 8, 3'b001), I_BNE,  1, 32'(IMMS[k] * 2));
      legal(B(IMMS[k] * 2, 7, 8, 3'b100), I_BLT,  1, 32'(IMMS[k] * 2));
      legal(B(IMMS[k] * 2, 7, 8, 3'b101), I_BGE,  1, 32'(IMMS[k] * 2));
      legal(B(IMMS[k] * 2, 7, 8, 3'b110), I_BLTU, 1, 32'(IMMS[k] * 2));
      legal(B(IMMS[k] * 2, 7, 8, 3'b111), I_BGEU, 1, 32'(IMMS[k] * 2));
    end
    legal(B(4094, 31, 30, 3'b000), I_BEQ, 1, 32'd4094);
    legal(B(-4096, 31, 30, 3'b000), I_BEQ, 1, 32'hFFFF_F000);

    // ---------------- loads / stores ----------------
    foreach (IMMS[k]) begin
      legal(I(IMMS[k], 10, 3'b000, 11, OP_LOAD), I_LB,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 10, 3'b001, 11, OP_LOAD), I_LH,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 10, 3'b010, 11, OP_LOAD), I_LW,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 10, 3'b100, 11, OP_LOAD), I_LBU, 1, 32'(IMMS[k]));
      legal(I(IMMS[k], 10, 3'b101, 11, OP_LOAD), I_LHU, 1, 32'(IMMS[k]));
      legal(S(IMMS[k], 12, 13, 3'b000), I_SB, 1, 32'(IMMS[k]));
      legal(S(IMMS[k], 12, 13, 3'b001), I_SH, 1, 32'(IMMS[k]));
      legal(S(IMMS[k], 12, 13, 3'b010), I_SW, 1, 32'(IMMS[k]));
    end

    // ---------------- OP-IMM ----------------
    foreach (IMMS[k]) begin
      legal(I(IMMS[k], 14, 3'b000, 15, OP_IMM), I_ADDI,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 14, 3'b010, 15, OP_IMM), I_SLTI,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 14, 3'b011, 15, OP_IMM), I_SLTIU, 1, 32'(IMMS[k]));
      legal(I(IMMS[k], 14, 3'b100, 15, OP_IMM), I_XORI,  1, 32'(IMMS[k]));
      legal(I(IMMS[k], 14, 3'b110, 15, OP_IMM), I_ORI,   1, 32'(IMMS[k]));
      legal(I(IMMS[k], 14, 3'b111, 15, OP_IMM), I_ANDI,  1, 32'(IMMS[k]));
    end
    for (int sh = 0; sh < 32; sh += 31) begin
      legal(R(7'h00, sh, 16, 3'b001, 17, OP_IMM), I_SLLI, 0, 0);
      legal(R(7'h00, sh, 16, 3'b101, 17, OP_IMM), I_SRLI, 0, 0);
      legal(R(7'h20, sh, 16, 3'b101, 17, OP_IMM), I_SRAI, 0, 0);
    end

    // ---------------- OP (R-type) ----------------
    legal(R(7'h00, 3, 2, 3'b000, 1, OP_REG), I_ADD,  0, 0);
    legal(R(7'h20, 3, 2, 3'b000, 1, OP_REG), I_SUB,  0, 0);
    legal(R(7'h00, 3, 2, 3'b001, 1, OP_REG), I_SLL,  0, 0);
    legal(R(7'h00, 3, 2, 3'b010, 1, OP_REG), I_SLT,  0, 0);
    legal(R(7'h00, 3, 2, 3'b011, 1, OP_REG), I_SLTU, 0, 0);
    legal(R(7'h00, 3, 2, 3'b100, 1, OP_REG), I_XOR,  0, 0);
    legal(R(7'h00, 3, 2, 3'b101, 1, OP_REG), I_SRL,  0, 0);
    legal(R(7'h20, 3, 2, 3'b101, 1, OP_REG), I_SRA,  0, 0);
    legal(R(7'h00, 3, 2, 3'b110, 1, OP_REG), I_OR,   0, 0);
    legal(R(7'h00, 3, 2, 3'b111, 1, OP_REG), I_AND,  0, 0);

    // ---------------- misc ----------------
    legal(32'h0FF0_000F, I_FENCE,  0, 0);
    legal(32'h0000_0073, I_ECALL,  0, 0);
    legal(32'h0010_0073, I_EBREAK, 0, 0);

    // ---------------- golden encodings (GNU objdump) ----------------
    legal(32'h0000_0013, I_ADDI, 1, 32'h0);            // nop
    legal(32'hFFF0_0093, I_ADDI, 1, 32'hFFFF_FFFF);    // addi x1,x0,-1
    legal(32'h0001_02B7, I_LUI,  1, 32'h0001_0000);    // lui  t0,0x10
    legal(32'h0000_8067, I_JALR, 1, 32'h0);            // ret
    legal(32'h0053_2023, I_SW,   1, 32'h0);            // sw   t0,0(t1)
    legal(32'h0000_006F, I_JAL,  1, 32'h0);            // j    .
    legal(32'hFE00_0EE3, I_BEQ,  1, 32'hFFFF_FFFC);    // beqz zero,.-4
    legal(32'h4000_D093, I_SRAI, 0, 0);                // srai x1,x1,0
    legal(32'h00A5_A023, I_SW,   1, 32'h0);            // sw a0,0(a1)

    // ---------------- control-signal spot checks ----------------
    ctrl(32'h0000_0013, 1,0,0,0,0,0, WB_ALU,  "addi");
    ctrl(32'h0005_A503, 1,1,0,0,0,0, WB_LOAD, "lw");
    ctrl(32'h00A5_A023, 0,0,1,0,0,0, WB_ALU,  "sw");
    ctrl(32'hFE00_0EE3, 0,0,0,1,0,0, WB_ALU,  "beq");
    ctrl(32'h0000_006F, 1,0,0,0,1,0, WB_PC4,  "jal");
    ctrl(32'h0000_8067, 1,0,0,0,0,1, WB_PC4,  "jalr");
    ctrl(32'h0FF0_000F, 0,0,0,0,0,0, WB_ALU,  "fence");

    // ---------------- illegal / unsupported ----------------
    bad(32'h0000_0000, "all zeros");
    bad(32'hFFFF_FFFF, "all ones");
    bad(R(7'h01, 3, 2, 3'b000, 1, OP_REG), "mul (M ext)");
    bad(R(7'h01, 3, 2, 3'b100, 1, OP_REG), "div (M ext)");
    bad(R(7'h20, 3, 2, 3'b001, 1, OP_REG), "sll with funct7=0x20");
    bad(R(7'h20, 3, 2, 3'b111, 1, OP_REG), "and with funct7=0x20");
    bad(R(7'h20, 3, 2, 3'b001, 1, OP_IMM), "slli with funct7=0x20");
    bad(R(7'h10, 3, 2, 3'b101, 1, OP_IMM), "srli with funct7=0x10");
    bad(R(7'h01, 3, 2, 3'b001, 1, OP_IMM), "slli shamt[5]=1 (RV64)");
    bad(I(0, 1, 3'b001, 1, OP_JALR), "jalr funct3=1");
    bad(B(8, 1, 2, 3'b010), "branch funct3=2");
    bad(B(8, 1, 2, 3'b011), "branch funct3=3");
    bad(I(0, 1, 3'b011, 2, OP_LOAD), "ld (RV64)");
    bad(I(0, 1, 3'b110, 2, OP_LOAD), "lwu (RV64)");
    bad(I(0, 1, 3'b111, 2, OP_LOAD), "load funct3=7");
    bad(S(0, 1, 2, 3'b011), "sd (RV64)");
    bad(S(0, 1, 2, 3'b100), "store funct3=4");
    bad(32'h0000_100F, "fence.i");
    bad(32'h3400_1173, "csrrw (Zicsr)");
    bad(32'h3020_0073, "mret");
    bad(32'h1050_0073, "wfi");
    bad(32'h0000_001B, "addiw (RV64 OP-IMM-32)");
    bad(32'h0000_202F, "amo (A ext)");
    bad(32'h0000_2007, "flw (F ext)");

    // ---------------- summary ----------------
    begin
      int n_seen = 0;
      foreach (seen[i]) n_seen += seen[i];
      $display("[TB_DEC] RESULT checks=%0d pass=%0d fail=%0d decoded_ids=%0d/%0d",
               n_pass + n_fail, n_pass, n_fail, n_seen, NUM_INSTR);
    end
    $finish;
  end

endmodule
