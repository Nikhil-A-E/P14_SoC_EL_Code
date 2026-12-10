// ============================================================================
// scrv_soc.sv  -  Minimal SoC: SCRV core + IMEM + DMEM + TOHOST port
// ----------------------------------------------------------------------------
//   IMEM : IMEM_WORDS x 32, combinational read (ROM / distributed RAM)
//   DMEM : DMEM_WORDS x 32 at 0x0001_0000, async read, sync byte-strobe write
//   TOHOST (0xFFFF_FFF0): a store here latches the test verdict
//            (1 = PASS, (n<<1)|1 = FAIL in test n - riscv-tests convention)
//   Unmapped reads return 0, unmapped writes are ignored.
//   imem_we/imem_waddr/imem_wdata: program-loader port (e.g. UART/JTAG
//   bootloader on an FPGA).  Tie to 0 when unused.  Keeping it in the
//   synthesised design also stops the tool from constant-folding the core
//   against one particular program image.
// ============================================================================
module scrv_soc
  import scrv_pkg::*;
#(
  parameter int    IMEM_WORDS = 1024,
  parameter int    DMEM_WORDS = 1024,
  parameter int    MON_EN     = 1,
  parameter string IMEM_INIT  = "",
  parameter string DMEM_INIT  = ""
)(
  input  logic        clk,
  input  logic        rst,
  input  logic        imem_we,
  input  logic [$clog2(IMEM_WORDS)-1:0] imem_waddr,
  input  logic [31:0] imem_wdata,
  output logic        halted,
  output logic [1:0]  halt_cause,
  output logic        tohost_valid,
  output logic [31:0] tohost_data
);

  localparam int IAW = $clog2(IMEM_WORDS);
  localparam int DAW = $clog2(DMEM_WORDS);

  // ---------------- core ----------------
  logic [31:0] imem_addr, imem_rdata;
  logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
  logic        dmem_re, dmem_we;
  logic [3:0]  dmem_wstrb;

  scrv_core #(.MON_EN(MON_EN)) u_core (
    .clk         (clk),
    .rst         (rst),
    .imem_addr   (imem_addr),
    .imem_rdata  (imem_rdata),
    .dmem_addr   (dmem_addr),
    .dmem_re     (dmem_re),
    .dmem_we     (dmem_we),
    .dmem_wstrb  (dmem_wstrb),
    .dmem_wdata  (dmem_wdata),
    .dmem_rdata  (dmem_rdata),
    .halted      (halted),
    .halt_cause  (halt_cause),
    .c_valid     (), .c_pc(), .c_instr(), .c_id(), .c_rd_we(), .c_rd(),
    .c_rd_wdata  (), .c_mem_re(), .c_mem_we(), .c_mem_addr(), .c_mem_wstrb(),
    .c_mem_wdata (), .c_next_pc(),
    .mon_sig     (), .mon_instret(), .mon_cov()
  );

  // ---------------- instruction memory ----------------
  logic [31:0] imem [0:IMEM_WORDS-1];

  initial begin
    for (int i = 0; i < IMEM_WORDS; i++) imem[i] = 32'h0;
    if (IMEM_INIT != "") $readmemh(IMEM_INIT, imem);
  end

  always @(posedge clk) begin
    if (imem_we) imem[imem_waddr] <= imem_wdata;
  end

  assign imem_rdata = imem[imem_addr[IAW+1:2]];

  // ---------------- data memory ----------------
  logic [31:0] dmem [0:DMEM_WORDS-1];
  logic        dsel;
  logic [DAW-1:0] didx;

  initial begin
    for (int i = 0; i < DMEM_WORDS; i++) dmem[i] = 32'h0;
    if (DMEM_INIT != "") $readmemh(DMEM_INIT, dmem);
  end

  assign dsel = (dmem_addr[31:16] == 16'h0001) && (dmem_addr[15:DAW+2] == '0);
  assign didx = dmem_addr[DAW+1:2];

  always @(posedge clk) begin
    if (dmem_we && dsel) begin
      if (dmem_wstrb[0]) dmem[didx][7:0]   <= dmem_wdata[7:0];
      if (dmem_wstrb[1]) dmem[didx][15:8]  <= dmem_wdata[15:8];
      if (dmem_wstrb[2]) dmem[didx][23:16] <= dmem_wdata[23:16];
      if (dmem_wstrb[3]) dmem[didx][31:24] <= dmem_wdata[31:24];
    end
  end

  assign dmem_rdata = dsel ? dmem[didx] : 32'h0;

  // ---------------- TOHOST ----------------
  always_ff @(posedge clk) begin
    if (rst) begin
      tohost_valid <= 1'b0;
      tohost_data  <= 32'h0;
    end else if (dmem_we && (dmem_addr == TOHOST_ADDR)) begin
      tohost_valid <= 1'b1;
      tohost_data  <= dmem_wdata;
    end
  end

endmodule
