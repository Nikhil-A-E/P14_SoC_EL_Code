# ============================================================================
# scrv_soc.xdc - timing constraints for the SCRV SoC (core + 4 KB IMEM + 4 KB DMEM)
# ----------------------------------------------------------------------------
# Target part: xc7a35tcpg236-1 (Artix-7). The design was synthesised and
# implemented in Vivado 2025.2 for area and timing only; it was not run on a
# board, so no PACKAGE_PIN / IOSTANDARD constraints are given here.
#
# synth/synth.tcl applies the same clock inline (create_clock, 10 ns) so that
# the period can be changed from the command line with -tclargs.
# ============================================================================

# 100 MHz target clock. The single-cycle loop closes at about 18-19.5 ns
# (Fmax 53.9 MHz with MON_EN=0, 51.3 MHz with MON_EN=1), so this constraint
# reports a negative slack that is used to compute Fmax = 1000/(10 - WNS).
create_clock -name clk -period 10.000 [get_ports clk]
