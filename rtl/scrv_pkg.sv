// ============================================================================
// scrv_pkg.sv  -  Shared constants for the SCRV (Self-Checking RISC-V) core
// ----------------------------------------------------------------------------
// SCRV implements the RV32I unprivileged integer subset (37 computational /
// control / memory instructions) plus FENCE (as a NOP) and ECALL/EBREAK
// (as a clean "halt").  No CSRs, no traps: any illegal or misaligned
// operation stops the core with a cause code instead.
// ============================================================================
package scrv_pkg;

  // --------------------------------------------------------------------------
  // Major opcodes (instr[6:0])
  // --------------------------------------------------------------------------
  localparam logic [6:0] OP_LUI    = 7'b0110111;
  localparam logic [6:0] OP_AUIPC  = 7'b0010111;
  localparam logic [6:0] OP_JAL    = 7'b1101111;
  localparam logic [6:0] OP_JALR   = 7'b1100111;
  localparam logic [6:0] OP_BRANCH = 7'b1100011;
  localparam logic [6:0] OP_LOAD   = 7'b0000011;
  localparam logic [6:0] OP_STORE  = 7'b0100011;
  localparam logic [6:0] OP_IMM    = 7'b0010011;
  localparam logic [6:0] OP_REG    = 7'b0110011;
  localparam logic [6:0] OP_FENCE  = 7'b0001111;
  localparam logic [6:0] OP_SYSTEM = 7'b1110011;

  // --------------------------------------------------------------------------
  // ALU operations
  // --------------------------------------------------------------------------
  localparam logic [3:0] ALU_ADD  = 4'd0;
  localparam logic [3:0] ALU_SUB  = 4'd1;
  localparam logic [3:0] ALU_SLL  = 4'd2;
  localparam logic [3:0] ALU_SLT  = 4'd3;
  localparam logic [3:0] ALU_SLTU = 4'd4;
  localparam logic [3:0] ALU_XOR  = 4'd5;
  localparam logic [3:0] ALU_SRL  = 4'd6;
  localparam logic [3:0] ALU_SRA  = 4'd7;
  localparam logic [3:0] ALU_OR   = 4'd8;
  localparam logic [3:0] ALU_AND  = 4'd9;

  // ALU operand-A source
  localparam logic [1:0] A_RS1  = 2'd0;
  localparam logic [1:0] A_PC   = 2'd1;
  localparam logic [1:0] A_ZERO = 2'd2;

  // Write-back source
  localparam logic [1:0] WB_ALU  = 2'd0;
  localparam logic [1:0] WB_LOAD = 2'd1;
  localparam logic [1:0] WB_PC4  = 2'd2;

  // Memory access size (matches funct3[1:0] of loads/stores)
  localparam logic [1:0] SZ_B = 2'd0;
  localparam logic [1:0] SZ_H = 2'd1;
  localparam logic [1:0] SZ_W = 2'd2;

  // Halt causes
  localparam logic [1:0] HALT_NONE     = 2'd0;
  localparam logic [1:0] HALT_ENV      = 2'd1;  // ECALL / EBREAK retired
  localparam logic [1:0] HALT_ILLEGAL  = 2'd2;  // undecodable instruction
  localparam logic [1:0] HALT_MISALIGN = 2'd3;  // misaligned load/store/jump target

  // --------------------------------------------------------------------------
  // Instruction IDs (one bit each in the hardware coverage bitmap)
  // --------------------------------------------------------------------------
  localparam int NUM_INSTR = 40;
  localparam logic [5:0]
    I_LUI  = 6'd0,  I_AUIPC = 6'd1,  I_JAL  = 6'd2,  I_JALR  = 6'd3,
    I_BEQ  = 6'd4,  I_BNE   = 6'd5,  I_BLT  = 6'd6,  I_BGE   = 6'd7,
    I_BLTU = 6'd8,  I_BGEU  = 6'd9,
    I_LB   = 6'd10, I_LH    = 6'd11, I_LW   = 6'd12, I_LBU   = 6'd13, I_LHU = 6'd14,
    I_SB   = 6'd15, I_SH    = 6'd16, I_SW   = 6'd17,
    I_ADDI = 6'd18, I_SLTI  = 6'd19, I_SLTIU= 6'd20, I_XORI  = 6'd21,
    I_ORI  = 6'd22, I_ANDI  = 6'd23, I_SLLI = 6'd24, I_SRLI  = 6'd25, I_SRAI = 6'd26,
    I_ADD  = 6'd27, I_SUB   = 6'd28, I_SLL  = 6'd29, I_SLT   = 6'd30, I_SLTU = 6'd31,
    I_XOR  = 6'd32, I_SRL   = 6'd33, I_SRA  = 6'd34, I_OR    = 6'd35, I_AND  = 6'd36,
    I_FENCE= 6'd37, I_ECALL = 6'd38, I_EBREAK=6'd39;

  // --------------------------------------------------------------------------
  // Memory map
  // --------------------------------------------------------------------------
  //   0x0000_0000 .. 0x0000_0FFF  IMEM (instruction fetch port only, 4 KB)
  //   0x0001_0000 .. 0x0001_0FFF  DMEM (4 KB, byte-addressable)
  //   0xFFFF_FF00 .. 0xFFFF_FF1F  Self-check monitor (inside the core)
  //   0xFFFF_FFF0                 TOHOST (write: test verdict, in the SoC)
  localparam logic [31:0] MON_BASE    = 32'hFFFF_FF00;
  localparam logic [31:0] TOHOST_ADDR = 32'hFFFF_FFF0;

  // Monitor register offsets (addr[4:2])
  localparam logic [2:0] MON_SIG     = 3'd0;  // RW  32-bit retirement signature (MISR)
  localparam logic [2:0] MON_INSTRET = 3'd1;  // R   retired-instruction counter
  localparam logic [2:0] MON_COV_LO  = 3'd2;  // R   coverage bitmap [31:0]
  localparam logic [2:0] MON_COV_HI  = 3'd3;  // R   coverage bitmap [39:32]
  localparam logic [2:0] MON_COV_CNT = 3'd4;  // R   {NUM_INSTR[15:0], popcount[15:0]}
  localparam logic [2:0] MON_ID      = 3'd5;  // R   0x5343_5256 = "SCRV"

  localparam logic [31:0] MON_ID_VALUE = 32'h5343_5256;

endpackage
