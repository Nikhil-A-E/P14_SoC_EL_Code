// ============================================================================
// scrv_decoder.sv  -  Instruction decoder + immediate generator
// ----------------------------------------------------------------------------
// Fully checks every encoding of the supported subset (opcode, funct3, funct7
// and the fixed fields of ECALL/EBREAK).  Anything else raises `illegal`.
// Also emits a 6-bit instruction ID used by the hardware coverage monitor.
// ============================================================================
module scrv_decoder
  import scrv_pkg::*;
(
  input  logic [31:0] instr,

  output logic [5:0]  id,          // instruction ID (see scrv_pkg I_*)
  output logic        illegal,

  output logic [4:0]  rs1,
  output logic [4:0]  rs2,
  output logic [4:0]  rd,
  output logic [31:0] imm,

  output logic [3:0]  alu_op,
  output logic [1:0]  a_sel,       // A_RS1 / A_PC / A_ZERO
  output logic        b_imm,       // 1: operand B = imm, 0: operand B = rs2
  output logic        rf_we,
  output logic [1:0]  wb_sel,      // WB_ALU / WB_LOAD / WB_PC4

  output logic        is_load,
  output logic        is_store,
  output logic [1:0]  mem_size,    // SZ_B / SZ_H / SZ_W
  output logic        mem_unsigned,

  output logic        is_branch,
  output logic [2:0]  br_funct3,
  output logic        is_jal,
  output logic        is_jalr,
  output logic        is_env       // ECALL / EBREAK
);

  logic [6:0] opcode;
  logic [2:0] funct3;
  logic [6:0] funct7;

  assign opcode = instr[6:0];
  assign funct3 = instr[14:12];
  assign funct7 = instr[31:25];

  assign rs1 = instr[19:15];
  assign rs2 = instr[24:20];
  assign rd  = instr[11:7];

  // ---------------- immediates ----------------
  logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j;
  assign imm_i = {{20{instr[31]}}, instr[31:20]};
  assign imm_s = {{20{instr[31]}}, instr[31:25], instr[11:7]};
  assign imm_b = {{19{instr[31]}}, instr[31], instr[7], instr[30:25], instr[11:8], 1'b0};
  assign imm_u = {instr[31:12], 12'b0};
  assign imm_j = {{11{instr[31]}}, instr[31], instr[19:12], instr[20], instr[30:21], 1'b0};

  // ---------------- main decode ----------------
  always_comb begin
    // safe defaults = "do nothing"
    id           = I_ADDI;
    illegal      = 1'b0;
    imm          = imm_i;
    alu_op       = ALU_ADD;
    a_sel        = A_RS1;
    b_imm        = 1'b1;
    rf_we        = 1'b0;
    wb_sel       = WB_ALU;
    is_load      = 1'b0;
    is_store     = 1'b0;
    mem_size     = funct3[1:0];
    mem_unsigned = funct3[2];
    is_branch    = 1'b0;
    br_funct3    = funct3;
    is_jal       = 1'b0;
    is_jalr      = 1'b0;
    is_env       = 1'b0;

    case (opcode)
      // ------------------------------------------------------------ U-type
      OP_LUI: begin
        id = I_LUI;  imm = imm_u;  a_sel = A_ZERO;  rf_we = 1'b1;
      end
      OP_AUIPC: begin
        id = I_AUIPC; imm = imm_u; a_sel = A_PC;    rf_we = 1'b1;
      end

      // ------------------------------------------------------------ jumps
      OP_JAL: begin
        id = I_JAL;  imm = imm_j;  is_jal = 1'b1;  rf_we = 1'b1;  wb_sel = WB_PC4;
      end
      OP_JALR: begin
        id = I_JALR; imm = imm_i;  is_jalr = 1'b1; rf_we = 1'b1;  wb_sel = WB_PC4;
        if (funct3 != 3'b000) illegal = 1'b1;
      end

      // ------------------------------------------------------------ branches
      OP_BRANCH: begin
        imm = imm_b;  is_branch = 1'b1;  b_imm = 1'b0;  alu_op = ALU_SUB;
        case (funct3)
          3'b000: id = I_BEQ;
          3'b001: id = I_BNE;
          3'b100: id = I_BLT;
          3'b101: id = I_BGE;
          3'b110: id = I_BLTU;
          3'b111: id = I_BGEU;
          default: illegal = 1'b1;
        endcase
      end

      // ------------------------------------------------------------ loads
      OP_LOAD: begin
        imm = imm_i;  is_load = 1'b1;  rf_we = 1'b1;  wb_sel = WB_LOAD;
        case (funct3)
          3'b000: id = I_LB;
          3'b001: id = I_LH;
          3'b010: id = I_LW;
          3'b100: id = I_LBU;
          3'b101: id = I_LHU;
          default: illegal = 1'b1;
        endcase
      end

      // ------------------------------------------------------------ stores
      OP_STORE: begin
        imm = imm_s;  is_store = 1'b1;
        case (funct3)
          3'b000: id = I_SB;
          3'b001: id = I_SH;
          3'b010: id = I_SW;
          default: illegal = 1'b1;
        endcase
      end

      // ------------------------------------------------------------ OP-IMM
      OP_IMM: begin
        imm = imm_i;  rf_we = 1'b1;
        case (funct3)
          3'b000: begin id = I_ADDI;  alu_op = ALU_ADD;  end
          3'b010: begin id = I_SLTI;  alu_op = ALU_SLT;  end
          3'b011: begin id = I_SLTIU; alu_op = ALU_SLTU; end
          3'b100: begin id = I_XORI;  alu_op = ALU_XOR;  end
          3'b110: begin id = I_ORI;   alu_op = ALU_OR;   end
          3'b111: begin id = I_ANDI;  alu_op = ALU_AND;  end
          3'b001: begin
            id = I_SLLI; alu_op = ALU_SLL;
            if (funct7 != 7'b0000000) illegal = 1'b1;
          end
          3'b101: begin
            if (funct7 == 7'b0000000)      begin id = I_SRLI; alu_op = ALU_SRL; end
            else if (funct7 == 7'b0100000) begin id = I_SRAI; alu_op = ALU_SRA; end
            else illegal = 1'b1;
          end
          default: illegal = 1'b1;
        endcase
      end

      // ------------------------------------------------------------ OP (R-type)
      OP_REG: begin
        b_imm = 1'b0;  rf_we = 1'b1;
        if (funct7 == 7'b0000000) begin
          case (funct3)
            3'b000: begin id = I_ADD;  alu_op = ALU_ADD;  end
            3'b001: begin id = I_SLL;  alu_op = ALU_SLL;  end
            3'b010: begin id = I_SLT;  alu_op = ALU_SLT;  end
            3'b011: begin id = I_SLTU; alu_op = ALU_SLTU; end
            3'b100: begin id = I_XOR;  alu_op = ALU_XOR;  end
            3'b101: begin id = I_SRL;  alu_op = ALU_SRL;  end
            3'b110: begin id = I_OR;   alu_op = ALU_OR;   end
            default:begin id = I_AND;  alu_op = ALU_AND;  end  // 3'b111
          endcase
        end else if (funct7 == 7'b0100000) begin
          case (funct3)
            3'b000:  begin id = I_SUB; alu_op = ALU_SUB; end
            3'b101:  begin id = I_SRA; alu_op = ALU_SRA; end
            default: illegal = 1'b1;
          endcase
        end else begin
          illegal = 1'b1;
        end
      end

      // ------------------------------------------------------------ FENCE (NOP)
      OP_FENCE: begin
        id = I_FENCE;
        if (funct3 != 3'b000) illegal = 1'b1;   // FENCE.I etc. not supported
      end

      // ------------------------------------------------------------ SYSTEM
      OP_SYSTEM: begin
        if      (instr == 32'h0000_0073) begin id = I_ECALL;  is_env = 1'b1; end
        else if (instr == 32'h0010_0073) begin id = I_EBREAK; is_env = 1'b1; end
        else illegal = 1'b1;                     // CSR*, MRET, WFI ... not supported
      end

      default: illegal = 1'b1;
    endcase

    // An illegal instruction must have no side effects.
    if (illegal) begin
      rf_we     = 1'b0;
      is_load   = 1'b0;
      is_store  = 1'b0;
      is_branch = 1'b0;
      is_jal    = 1'b0;
      is_jalr   = 1'b0;
      is_env    = 1'b0;
    end
  end

endmodule
