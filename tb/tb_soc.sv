// ============================================================================
// tb_soc.sv  -  System-level directed testbench for the SCRV SoC
// ----------------------------------------------------------------------------
// Runs a list of test programs back-to-back in ONE simulation:
//
//   +TESTLIST=<file>   each line:  <name> <imem.hex> <dmem.hex|-> <max_cycles>
//   +OUTDIR=<dir>      where <name>.trace / <name>.state are written
//   +VCD=<file>        optional VCD waveform dump (tools/plot_waves.py)
//
// For every retired instruction the RVFI-style commit port is logged to
// <name>.trace; at the end the architectural state (GPRs, non-zero DMEM words,
// TOHOST verdict, halt cause, monitor signature / instret / coverage) is
// written to <name>.state.  tools/run_regression.py compares both files with
// the golden ISS (tools/rviss.py).
//
// Fault-injection campaign (compile with -d SCRV_FI, run with +FI):
//   for the FIRST test of the list: one golden run, then 4 sites x 32 bits x
//   {stuck-at-0, stuck-at-1} = 256 faulty runs.  One CSV line per run in
//   <OUTDIR>/fi_<name>.csv  (site,bit,type,end,tohost,halt,sig,cycles).
// ============================================================================
`timescale 1ns/1ps

module tb_soc;
  import scrv_pkg::*;

  localparam int IMEM_WORDS = 1024;
  localparam int DMEM_WORDS = 1024;

  logic        clk = 1'b0;
  logic        rst = 1'b1;
  logic        halted;
  logic [1:0]  halt_cause;
  logic        tohost_valid;
  logic [31:0] tohost_data;

  always #5 clk = ~clk;   // 100 MHz nominal

  scrv_soc #(
    .IMEM_WORDS (IMEM_WORDS),
    .DMEM_WORDS (DMEM_WORDS),
    .MON_EN     (1)
  ) dut (
    .clk          (clk),
    .rst          (rst),
    .imem_we      (1'b0),
    .imem_waddr   ('0),
    .imem_wdata   (32'h0),
    .halted       (halted),
    .halt_cause   (halt_cause),
    .tohost_valid (tohost_valid),
    .tohost_data  (tohost_data)
  );

  // ---------------- commit-port shortcuts ----------------
  wire        c_valid     = dut.u_core.c_valid;
  wire [31:0] c_pc        = dut.u_core.c_pc;
  wire [31:0] c_instr     = dut.u_core.c_instr;
  wire [5:0]  c_id        = dut.u_core.c_id;
  wire        c_rd_we     = dut.u_core.c_rd_we;
  wire [4:0]  c_rd        = dut.u_core.c_rd;
  wire [31:0] c_rd_wdata  = dut.u_core.c_rd_wdata;
  wire        c_mem_re    = dut.u_core.c_mem_re;
  wire        c_mem_we    = dut.u_core.c_mem_we;
  wire [31:0] c_mem_addr  = dut.u_core.c_mem_addr;
  wire [3:0]  c_mem_wstrb = dut.u_core.c_mem_wstrb;
  wire [31:0] c_mem_wdata = dut.u_core.c_mem_wdata;
  wire [31:0] c_next_pc   = dut.u_core.c_next_pc;

  // ---------------- per-run results ----------------
  string       end_reason;
  int unsigned cycles;
  int unsigned n_tests, n_tohost_pass;

  // Independent ground truth for the FI study: a 64-bit FNV-1a digest of the
  // complete commit stream (different hash family than the on-chip MISR).
  longint unsigned tdig;
  function automatic longint unsigned fnv(input longint unsigned h, input logic [31:0] w);
    return (h ^ {32'h0, w}) * 64'h0000_0100_0000_01B3;
  endfunction

  // --------------------------------------------------------------------------
  task automatic load_program(input string ihex, input string dhex);
    for (int i = 0; i < IMEM_WORDS; i++) dut.imem[i] = 32'h0;
    for (int i = 0; i < DMEM_WORDS; i++) dut.dmem[i] = 32'h0;
    for (int i = 0; i < 32; i++)         dut.u_core.u_rf.regs[i] = 32'h0;
    $readmemh(ihex, dut.imem);
    if (dhex != "-") $readmemh(dhex, dut.dmem);
  endtask

  // Run the loaded program until TOHOST write / halt / timeout.
  // fd_trace = 0 disables trace logging (used by the FI campaign).
  task automatic run_program(input int unsigned max_cycles, input int fd_trace);
    rst = 1'b1;
    repeat (3) @(posedge clk);
    @(negedge clk) rst = 1'b0;
    cycles     = 0;
    end_reason = "TIMEOUT";
    tdig       = 64'hCBF2_9CE4_8422_2325;
    // Sample the commit port in the middle of every cycle, starting with the
    // very first cycle after reset is released.
    forever begin
      #1;
      if (halted) begin
        end_reason = "HALT";
        tdig = fnv(tdig, {30'h0, halt_cause});
        break;
      end
      if (c_valid) begin
        tdig = fnv(tdig, c_pc);
        tdig = fnv(tdig, c_instr);
        tdig = fnv(tdig, c_rd_we ? {27'h0, c_rd} : 32'h0);
        tdig = fnv(tdig, c_rd_we ? c_rd_wdata : 32'h0);
        tdig = fnv(tdig, {c_mem_re, c_mem_we, 26'h0, c_mem_wstrb});
        tdig = fnv(tdig, c_mem_addr);
        tdig = fnv(tdig, c_mem_wdata);
        tdig = fnv(tdig, c_next_pc);
        if (fd_trace != 0)
          $fdisplay(fd_trace, "C %08x %08x %0d %02d %08x %0d %0d %08x %1x %08x %08x %02d",
                    c_pc, c_instr, c_rd_we, c_rd, (c_rd_we ? c_rd_wdata : 32'h0),
                    c_mem_re, c_mem_we, c_mem_addr, c_mem_wstrb, c_mem_wdata,
                    c_next_pc, c_id);
        if (c_mem_we && (c_mem_addr == TOHOST_ADDR)) begin
          cycles++;
          @(posedge clk); #1;
          end_reason = "TOHOST";
          break;
        end
      end
      cycles++;
      if (cycles >= max_cycles) begin
        @(posedge clk); #1;
        break;
      end
      @(negedge clk);
    end
  endtask

  task automatic dump_state(input string fname, input string name);
    int fd;
    fd = $fopen(fname, "w");
    $fdisplay(fd, "name %s", name);
    $fdisplay(fd, "end %s", end_reason);
    $fdisplay(fd, "tohost %08x", tohost_valid ? tohost_data : 32'h0);
    $fdisplay(fd, "halt_cause %0d", halt_cause);
    $fdisplay(fd, "cycles %0d", cycles);
    $fdisplay(fd, "sig %08x", dut.u_core.mon_sig);
    $fdisplay(fd, "instret %0d", dut.u_core.mon_instret);
    $fdisplay(fd, "cov %010x", dut.u_core.mon_cov);
    $fdisplay(fd, "tdig %016x", tdig);
    for (int i = 0; i < 32; i++)
      $fdisplay(fd, "x%0d %08x", i, dut.u_core.u_rf.regs[i]);
    for (int i = 0; i < DMEM_WORDS; i++)
      if (dut.dmem[i] != 32'h0)
        $fdisplay(fd, "M %08x %08x", 32'h0001_0000 + 4*i, dut.dmem[i]);
    $fclose(fd);
  endtask

`ifdef SCRV_FI
  task automatic set_fault(input int site, input int bitn, input int sa1);
    logic [31:0] am, om;
    am = 32'hFFFF_FFFF;
    om = 32'h0;
    if (site >= 0) begin
      if (sa1) om = 32'h1 << bitn;
      else     am = ~(32'h1 << bitn);
    end
    dut.u_core.fi_alu_and = 32'hFFFF_FFFF;  dut.u_core.fi_alu_or = 32'h0;
    dut.u_core.fi_rs1_and = 32'hFFFF_FFFF;  dut.u_core.fi_rs1_or = 32'h0;
    dut.u_core.fi_rs2_and = 32'hFFFF_FFFF;  dut.u_core.fi_rs2_or = 32'h0;
    dut.u_core.fi_ld_and  = 32'hFFFF_FFFF;  dut.u_core.fi_ld_or  = 32'h0;
    case (site)
      0: begin dut.u_core.fi_alu_and = am; dut.u_core.fi_alu_or = om; end
      1: begin dut.u_core.fi_rs1_and = am; dut.u_core.fi_rs1_or = om; end
      2: begin dut.u_core.fi_rs2_and = am; dut.u_core.fi_rs2_or = om; end
      3: begin dut.u_core.fi_ld_and  = am; dut.u_core.fi_ld_or  = om; end
      default: ;
    endcase
  endtask
`endif

  // --------------------------------------------------------------------------
  initial begin
    string listfile, outdir, name, ihex, dhex, line;
    int    fl, n, fd_trace;
    int unsigned maxc;
    bit    fi_mode, vcd_on;

    if (!$value$plusargs("TESTLIST=%s", listfile)) begin
      $display("[TB] ERROR: +TESTLIST=<file> is required");
      $finish;
    end
    if (!$value$plusargs("OUTDIR=%s", outdir)) outdir = ".";
    fi_mode = $test$plusargs("FI");

    // optional waveform dump for report figures:  +VCD=<file.vcd>
    vcd_on = $value$plusargs("VCD=%s", line);
    if (vcd_on) begin
      $dumpfile(line);
      $dumpvars(0, tb_soc);
    end

    fl = $fopen(listfile, "r");
    if (fl == 0) begin
      $display("[TB] ERROR: cannot open %s", listfile);
      $finish;
    end

    n_tests = 0;
    n_tohost_pass = 0;

    while (!$feof(fl)) begin
      n = $fscanf(fl, "%s %s %s %d\n", name, ihex, dhex, maxc);
      if (n != 4) continue;

      if (!fi_mode) begin
        // ---------------- normal regression ----------------
        load_program(ihex, dhex);
        fd_trace = $fopen({outdir, "/", name, ".trace"}, "w");
        run_program(maxc, fd_trace);
        $fclose(fd_trace);
        dump_state({outdir, "/", name, ".state"}, name);
        n_tests++;
        if (end_reason == "TOHOST" && tohost_data == 32'h1) n_tohost_pass++;
        $display("[TB] %s end=%s tohost=%08x halt=%0d cycles=%0d sig=%08x cov=%010x",
                 name, end_reason, tohost_valid ? tohost_data : 32'h0, halt_cause,
                 cycles, dut.u_core.mon_sig, dut.u_core.mon_cov);
      end
`ifdef SCRV_FI
      else begin
        // ---------------- fault-injection campaign ----------------
        int fd_fi;
        fd_fi = $fopen({outdir, "/fi_", name, ".csv"}, "w");
        $fdisplay(fd_fi, "site,bit,type,end,tohost,halt,sig,cycles,tdig");
        for (int site = -1; site < 4; site++) begin
          for (int bitn = 0; bitn < 32; bitn++) begin
            for (int sa1 = 0; sa1 < 2; sa1++) begin
              if (site < 0 && (bitn != 0 || sa1 != 0)) continue;   // one golden run
              set_fault(site, bitn, sa1);
              load_program(ihex, dhex);
              run_program(maxc, 0);
              $fdisplay(fd_fi, "%0d,%0d,%0d,%s,%08x,%0d,%08x,%0d,%016x", site, bitn, sa1,
                        end_reason, tohost_valid ? tohost_data : 32'h0, halt_cause,
                        dut.u_core.mon_sig, cycles, tdig);
            end
          end
        end
        set_fault(-1, 0, 0);
        $fclose(fd_fi);
        $display("[TB] FI campaign on %s done", name);
        break;   // campaign uses only the first test in the list
      end
`else
      else begin
        $display("[TB] ERROR: +FI requires compiling with -d SCRV_FI");
        break;
      end
`endif
    end
    $fclose(fl);
    $display("[TB] DONE tests=%0d tohost_pass=%0d", n_tests, n_tohost_pass);
    if (vcd_on) repeat (3) @(posedge clk);   // a few idle cycles so a waveform shows the final state
    $finish;
  end

endmodule
