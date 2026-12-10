// ============================================================================
// tb_regfile.sv  -  Directed unit testbench for scrv_regfile
// ----------------------------------------------------------------------------
//  1. reset contents read as zero on both ports
//  2. unique pattern written to x1..x31, read back on both ports
//  3. x0 is hard-wired: writes are ignored on both ports
//  4. we = 0 blocks writes
//  5. read-during-write: old value until the clock edge, new value after
//  6. both ports read different registers simultaneously
// ============================================================================
`timescale 1ns/1ps

module tb_regfile;

  logic        clk = 1'b0;
  logic [4:0]  ra1, ra2, wa;
  logic [31:0] rd1, rd2, wd;
  logic        we;

  always #5 clk = ~clk;

  scrv_regfile dut (.clk(clk), .ra1(ra1), .ra2(ra2), .rd1(rd1), .rd2(rd2),
                    .we(we), .wa(wa), .wd(wd));

  int unsigned n_pass = 0, n_fail = 0;

  function automatic logic [31:0] pat(input int i);
    return (32'h0101_0101 * i) ^ 32'hA5A5_A5A5;
  endfunction

  task automatic expect_eq(input string what, input logic [31:0] got, input logic [31:0] exp);
    if (got !== exp) begin
      n_fail++;
      $display("[TB_RF] FAIL %s got=%08x exp=%08x", what, got, exp);
    end else n_pass++;
  endtask

  task automatic write(input logic [4:0] r, input logic [31:0] v, input logic en);
    @(negedge clk);
    wa = r; wd = v; we = en;
    @(negedge clk);
    we = 1'b0;
  endtask

  initial begin
    we = 0; wa = 0; wd = 0; ra1 = 0; ra2 = 0;

    // 1) initial contents
    for (int i = 0; i < 32; i++) begin
      ra1 = i; ra2 = 31 - i; #1;
      expect_eq($sformatf("init rd1 x%0d", i), rd1, 32'h0);
      expect_eq($sformatf("init rd2 x%0d", 31 - i), rd2, 32'h0);
    end

    // 2) write / read back all registers on both ports
    for (int i = 1; i < 32; i++) write(i, pat(i), 1'b1);
    for (int i = 1; i < 32; i++) begin
      ra1 = i; ra2 = i; #1;
      expect_eq($sformatf("rd1 x%0d", i), rd1, pat(i));
      expect_eq($sformatf("rd2 x%0d", i), rd2, pat(i));
    end

    // 3) x0 hard-wired to zero
    write(0, 32'hDEAD_BEEF, 1'b1);
    ra1 = 0; ra2 = 0; #1;
    expect_eq("x0 rd1", rd1, 32'h0);
    expect_eq("x0 rd2", rd2, 32'h0);

    // 4) write enable low must not write
    write(7, 32'h1234_5678, 1'b0);
    ra1 = 7; #1;
    expect_eq("we=0 x7", rd1, pat(7));

    // 5) read-during-write timing (async read, write at posedge)
    @(negedge clk);
    wa = 9; wd = 32'hCAFE_F00D; we = 1'b1; ra1 = 9; #1;
    expect_eq("rdw before edge", rd1, pat(9));
    @(posedge clk); #1;
    expect_eq("rdw after edge", rd1, 32'hCAFE_F00D);
    @(negedge clk) we = 1'b0;

    // 6) independent ports
    for (int i = 1; i < 31; i++) begin
      ra1 = i; ra2 = i + 1; #1;
      if (i == 9) expect_eq("dual rd1", rd1, 32'hCAFE_F00D);
      else        expect_eq("dual rd1", rd1, pat(i));
      if (i + 1 == 9) expect_eq("dual rd2", rd2, 32'hCAFE_F00D);
      else            expect_eq("dual rd2", rd2, pat(i + 1));
    end

    $display("[TB_RF] RESULT checks=%0d pass=%0d fail=%0d", n_pass + n_fail, n_pass, n_fail);
    $finish;
  end

endmodule
