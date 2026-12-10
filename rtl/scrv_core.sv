// ============================================================================
// scrv_core.sv  -  SCRV: single-cycle RV32I-subset core with self-check monitor
// ----------------------------------------------------------------------------
//  * Harvard interfaces: combinational-read instruction port + data port
//  * CPI = 1 for every instruction (single-cycle datapath)
//  * No traps: an illegal instruction, a misaligned load/store or a misaligned
//    jump/branch target stops the core (`halted`, `halt_cause`) without side
//    effects.  ECALL/EBREAK retire and then halt (HALT_ENV).
//  * RVFI-style commit port (c_*) for the testbench and the monitor
//  * MON_EN = 1 adds the novel Retirement Signature Unit + Instruction Coverage
//    Monitor (scrv_monitor) memory-mapped at 0xFFFF_FF00.  MON_EN = 0 removes
//    it so that its area/timing cost can be measured.
//  * `define SCRV_FI (simulation only) adds stuck-at fault-injection hooks.
// ============================================================================
module scrv_core
  import scrv_pkg::*;
#(
  parameter logic [31:0] RESET_PC = 32'h0000_0000,
  parameter int          MON_EN   = 1
)(
  input  logic                 clk,
  input  logic                 rst,          // synchronous, active-high

  // instruction port
  output logic [31:0]          imem_addr,
  input  logic [31:0]          imem_rdata,

  // data port (byte-addressed, word-wide, byte strobes)
  output logic [31:0]          dmem_addr,
  output logic                 dmem_re,
  output logic                 dmem_we,
  output logic [3:0]           dmem_wstrb,
  output logic [31:0]          dmem_wdata,
  input  logic [31:0]          dmem_rdata,

  // status
  output logic                 halted,
  output logic [1:0]           halt_cause,

  // commit port (one entry per retired instruction)
  output logic                 c_valid,
  output logic [31:0]          c_pc,
  output logic [31:0]          c_instr,
  output logic [5:0]           c_id,
  output logic                 c_rd_we,
  output logic [4:0]           c_rd,
  output logic [31:0]          c_rd_wdata,
  output logic                 c_mem_re,
  output logic                 c_mem_we,
  output logic [31:0]          c_mem_addr,
  output logic [3:0]           c_mem_wstrb,
  output logic [31:0]          c_mem_wdata,
  output logic [31:0]          c_next_pc,

  // monitor state (debug visibility; zero when MON_EN = 0)
  output logic [31:0]          mon_sig,
  output logic [31:0]          mon_instret,
  output logic [NUM_INSTR-1:0] mon_cov
);

  // ==========================================================================
  // Architectural state
  // ==========================================================================
  logic [31:0] pc_q;
  logic        halted_q;
  logic [1:0]  cause_q;

  assign imem_addr  = pc_q;
  assign halted     = halted_q;
  assign halt_cause = cause_q;

  logic [31:0] instr;
  assign instr = imem_rdata;

  // ==========================================================================
  // Decode
  // ==========================================================================
  logic [5:0]  id;
  logic        illegal;
  logic [4:0]  rs1, rs2, rd;
  logic [31:0] imm;
  logic [3:0]  alu_op;
  logic [1:0]  a_sel, wb_sel, mem_size;
  logic        b_imm, rf_we, is_load, is_store, mem_unsigned;
  logic        is_branch, is_jal, is_jalr, is_env;
  logic [2:0]  br_funct3;

  scrv_decoder u_dec (
    .instr        (instr),
    .id           (id),
    .illegal      (illegal),
    .rs1          (rs1),
    .rs2          (rs2),
    .rd           (rd),
    .imm          (imm),
    .alu_op       (alu_op),
    .a_sel        (a_sel),
    .b_imm        (b_imm),
    .rf_we        (rf_we),
    .wb_sel       (wb_sel),
    .is_load      (is_load),
    .is_store     (is_store),
    .mem_size     (mem_size),
    .mem_unsigned (mem_unsigned),
    .is_branch    (is_branch),
    .br_funct3    (br_funct3),
    .is_jal       (is_jal),
    .is_jalr      (is_jalr),
    .is_env       (is_env)
  );

  // ==========================================================================
  // Register file
  // ==========================================================================
  logic [31:0] rf_rd1, rf_rd2, wb_data;
  logic        rf_wr;

  scrv_regfile u_rf (
    .clk (clk),
    .ra1 (rs1),
    .ra2 (rs2),
    .rd1 (rf_rd1),
    .rd2 (rf_rd2),
    .we  (rf_wr),
    .wa  (rd),
    .wd  (wb_data)
  );

  // ==========================================================================
  // Fault-injection hooks (simulation only, `define SCRV_FI)
  //   value' = (value & and_mask) | or_mask      -> stuck-at-0 / stuck-at-1
  // ==========================================================================
  logic [31:0] rs1_v, rs2_v, alu_y, alu_y_raw, ld_raw;

`ifdef SCRV_FI
  logic [31:0] fi_alu_and = 32'hFFFF_FFFF, fi_alu_or = 32'h0;
  logic [31:0] fi_rs1_and = 32'hFFFF_FFFF, fi_rs1_or = 32'h0;
  logic [31:0] fi_rs2_and = 32'hFFFF_FFFF, fi_rs2_or = 32'h0;
  logic [31:0] fi_ld_and  = 32'hFFFF_FFFF, fi_ld_or  = 32'h0;
  assign rs1_v = (rf_rd1    & fi_rs1_and) | fi_rs1_or;
  assign rs2_v = (rf_rd2    & fi_rs2_and) | fi_rs2_or;
  assign alu_y = (alu_y_raw & fi_alu_and) | fi_alu_or;
`else
  assign rs1_v = rf_rd1;
  assign rs2_v = rf_rd2;
  assign alu_y = alu_y_raw;
`endif

  // ==========================================================================
  // Execute
  // ==========================================================================
  logic [31:0] alu_a, alu_b;
  logic        alu_eq, alu_lt, alu_ltu;

  always_comb begin
    case (a_sel)
      A_PC:    alu_a = pc_q;
      A_ZERO:  alu_a = 32'h0;
      default: alu_a = rs1_v;
    endcase
  end
  assign alu_b = b_imm ? imm : rs2_v;

  scrv_alu u_alu (
    .op  (alu_op),
    .a   (alu_a),
    .b   (alu_b),
    .y   (alu_y_raw),
    .eq  (alu_eq),
    .lt  (alu_lt),
    .ltu (alu_ltu)
  );

  // ---------------- branch resolution / next PC ----------------
  logic        br_cond, br_taken;
  logic [31:0] pc_plus4, pc_plus_imm, jalr_tgt, next_pc;

  always_comb begin
    case (br_funct3)
      3'b000:  br_cond =  alu_eq;   // BEQ
      3'b001:  br_cond = ~alu_eq;   // BNE
      3'b100:  br_cond =  alu_lt;   // BLT
      3'b101:  br_cond = ~alu_lt;   // BGE
      3'b110:  br_cond =  alu_ltu;  // BLTU
      3'b111:  br_cond = ~alu_ltu;  // BGEU
      default: br_cond = 1'b0;
    endcase
  end

  assign br_taken    = is_branch & br_cond;
  assign pc_plus4    = pc_q + 32'd4;
  assign pc_plus_imm = pc_q + imm;
  assign jalr_tgt    = {alu_y[31:1], 1'b0};
  assign next_pc     = is_jalr               ? jalr_tgt    :
                       (is_jal | br_taken)   ? pc_plus_imm :
                                               pc_plus4;

  // ==========================================================================
  // Load / store unit
  // ==========================================================================
  logic [31:0] mem_addr;
  logic        mis_ls, mis_tgt, mon_hit;
  logic [3:0]  st_strb;
  logic [31:0] st_wdata, st_val;
  logic [31:0] mon_rdata, ld_word, ld_shift, ld_val;

  assign mem_addr = alu_y;                       // rs1 + imm

  assign mis_ls  = (is_load | is_store) &
                   (((mem_size == SZ_H) & mem_addr[0]) |
                    ((mem_size == SZ_W) & (mem_addr[1:0] != 2'b00)));
  assign mis_tgt = (is_jal | is_jalr | br_taken) & next_pc[1];

  assign mon_hit = (MON_EN != 0) && (mem_addr[31:5] == MON_BASE[31:5]);

  always_comb begin
    case (mem_size)
      SZ_B: begin
        st_strb  = 4'b0001 << mem_addr[1:0];
        st_wdata = {4{rs2_v[7:0]}};
        st_val   = {24'h0, rs2_v[7:0]};
      end
      SZ_H: begin
        st_strb  = 4'b0011 << {mem_addr[1], 1'b0};
        st_wdata = {2{rs2_v[15:0]}};
        st_val   = {16'h0, rs2_v[15:0]};
      end
      default: begin
        st_strb  = 4'b1111;
        st_wdata = rs2_v;
        st_val   = rs2_v;
      end
    endcase
  end

`ifdef SCRV_FI
  assign ld_raw = (dmem_rdata & fi_ld_and) | fi_ld_or;
`else
  assign ld_raw = dmem_rdata;
`endif

  assign ld_word  = mon_hit ? mon_rdata : ld_raw;
  assign ld_shift = ld_word >> {mem_addr[1:0], 3'b000};

  always_comb begin
    case (mem_size)
      SZ_B:    ld_val = mem_unsigned ? {24'h0, ld_shift[7:0]}
                                     : {{24{ld_shift[7]}}, ld_shift[7:0]};
      SZ_H:    ld_val = mem_unsigned ? {16'h0, ld_shift[15:0]}
                                     : {{16{ld_shift[15]}}, ld_shift[15:0]};
      default: ld_val = ld_word;
    endcase
  end

  // ==========================================================================
  // Write-back / retirement control
  // ==========================================================================
  logic fault, retire;

  always_comb begin
    case (wb_sel)
      WB_LOAD: wb_data = ld_val;
      WB_PC4:  wb_data = pc_plus4;
      default: wb_data = alu_y;
    endcase
  end

  assign fault  = illegal | mis_ls | mis_tgt;
  assign retire = ~rst & ~halted_q & ~fault;
  assign rf_wr  = retire & rf_we;

  assign dmem_addr  = mem_addr;
  assign dmem_re    = ~rst & ~halted_q & ~fault & is_load & ~mon_hit;
  assign dmem_we    = retire & is_store & ~mon_hit;
  assign dmem_wstrb = st_strb;
  assign dmem_wdata = st_wdata;

  always_ff @(posedge clk) begin
    if (rst) begin
      pc_q     <= RESET_PC;
      halted_q <= 1'b0;
      cause_q  <= HALT_NONE;
    end else if (!halted_q) begin
      if (fault) begin
        halted_q <= 1'b1;
        cause_q  <= illegal ? HALT_ILLEGAL : HALT_MISALIGN;
      end else if (is_env) begin
        halted_q <= 1'b1;
        cause_q  <= HALT_ENV;
      end else begin
        pc_q     <= next_pc;
      end
    end
  end

  // ==========================================================================
  // Commit port
  // ==========================================================================
  assign c_valid     = retire;
  assign c_pc        = pc_q;
  assign c_instr     = instr;
  assign c_id        = id;
  assign c_rd_we     = rf_we & (rd != 5'd0);
  assign c_rd        = rd;
  assign c_rd_wdata  = wb_data;
  assign c_mem_re    = is_load;
  assign c_mem_we    = is_store;
  assign c_mem_addr  = (is_load | is_store) ? mem_addr : 32'h0;
  assign c_mem_wstrb = is_store ? st_strb  : 4'h0;
  assign c_mem_wdata = is_store ? st_wdata : 32'h0;
  assign c_next_pc   = next_pc;

  // ==========================================================================
  // Novel factor: self-check monitor (RSU + ICM)
  // ==========================================================================
  generate
    if (MON_EN != 0) begin : g_mon
      logic sig_wr;
      assign sig_wr = is_store & mon_hit & (mem_addr[4:2] == MON_SIG) & (mem_size == SZ_W);

      scrv_monitor u_mon (
        .clk       (clk),
        .rst       (rst),
        .retire    (retire),
        .id        (id),
        .pc        (pc_q),
        .instr     (instr),
        .wb_en     (rf_we & (rd != 5'd0)),
        .wb_data   (wb_data),
        .st_en     (is_store),
        .st_addr   (mem_addr),
        .st_val    (st_val),
        .sig_wr    (sig_wr),
        .sig_wdata (rs2_v),
        .rd_sel    (mem_addr[4:2]),
        .rdata     (mon_rdata),
        .sig       (mon_sig),
        .instret   (mon_instret),
        .cov       (mon_cov)
      );
    end else begin : g_nomon
      assign mon_rdata   = 32'h0;
      assign mon_sig     = 32'h0;
      assign mon_instret = 32'h0;
      assign mon_cov     = '0;
    end
  endgenerate

endmodule
