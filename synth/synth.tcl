# ============================================================================
# synth.tcl  -  Vivado non-project flow: area + timing estimates for SCRV
# ----------------------------------------------------------------------------
#   vivado -mode batch -source synth/synth.tcl [-tclargs <part> <period_ns>]
#
#   A) scrv_core alone, out-of-context synthesis, MON_EN = 0 and 1
#      -> core area and the exact cost of the novel self-check monitor
#   B) scrv_soc (core + 4 KB IMEM + 4 KB DMEM), synthesis + place + route,
#      MON_EN = 0 and 1 -> post-route timing (closed reg-to-reg loop
#      PC -> IMEM -> decode -> RF -> ALU -> DMEM -> RF write)
#
#   Results: results/synth/*.rpt and results/synth/summary.md
# ============================================================================
set root   [file normalize [file join [file dirname [info script]] ..]]
set part   xc7a35tcpg236-1
set period 10.0
if {$argc >= 1} { set part   [lindex $argv 0] }
if {$argc >= 2} { set period [lindex $argv 1] }

set out [file join $root results synth]
file mkdir $out
set rtl {scrv_pkg.sv scrv_alu.sv scrv_regfile.sv scrv_decoder.sv scrv_monitor.sv scrv_core.sv scrv_soc.sv}

proc load_rtl {} {
  global root rtl
  foreach f $rtl { read_verilog -sv [file join $root rtl $f] }
}

# --- pull numbers out of report_utilization ---------------------------------
proc util_numbers {} {
  set r [report_utilization -return_string]
  set v [dict create]
  foreach {key pat} {
      lut      {Slice LUTs\*?}
      lutlogic {LUT as Logic}
      lutmem   {LUT as Memory}
      ff       {Slice Registers}
      f7       {F7 Muxes}
      f8       {F8 Muxes}
      carry4   {CARRY4}
      dsp      {DSPs}
      bram     {Block RAM Tile}} {
    set re "\\|\\s*${pat}\\s*\\|\\s*(\\d+(?:\\.\\d+)?)"
    if {[regexp $re $r -> n]} { dict set v $key $n } else { dict set v $key 0 }
  }
  return $v
}

# --- one instance row of report_utilization -hierarchical --------------------
# columns: Total LUTs | Logic LUTs | LUTRAMs | SRLs | FFs
proc hier_row {inst} {
  set r [report_utilization -hierarchical -return_string]
  set re "\\|\\s*(?:\\S*\\.)?${inst}\\s*\\|\\s*\\S+\\s*\\|\\s*(\\d+)\\s*\\|\\s*(\\d+)\\s*\\|\\s*(\\d+)\\s*\\|\\s*(\\d+)\\s*\\|\\s*(\\d+)"
  if {[regexp $re $r -> tot logic lutram srl ff]} {
    return [list $tot $logic $lutram $ff]
  }
  return [list - - - -]
}

# --- worst setup path ---------------------------------------------------------
proc timing_numbers {period} {
  set p [lindex [get_timing_paths -delay_type max -max_paths 1 -nworst 1] 0]
  if {$p eq ""} { return [dict create wns NA fmax NA levels NA delay NA start NA end NA] }
  set wns [get_property SLACK $p]
  return [dict create \
    wns    $wns \
    fmax   [format %.1f [expr {1000.0 / ($period - $wns)}]] \
    levels [get_property LOGIC_LEVELS $p] \
    delay  [get_property DATAPATH_DELAY $p] \
    start  [get_property NAME [get_property STARTPOINT_PIN $p]] \
    end    [get_property NAME [get_property ENDPOINT_PIN $p]]]
}

set core_rows {}
set soc_rows  {}

# =============================================================================
# A) core only, out of context
# =============================================================================
foreach mon {0 1} {
  load_rtl
  synth_design -top scrv_core -part $part -mode out_of_context \
               -generic MON_EN=$mon -flatten_hierarchy rebuilt
  create_clock -name clk -period $period [get_ports clk]
  report_utilization               -file [file join $out core_mon${mon}_utilization.rpt]
  report_utilization -hierarchical -file [file join $out core_mon${mon}_utilization_hier.rpt]
  lappend core_rows [list $mon [util_numbers]]
  close_design
}

# Per-block breakdown: same core, hierarchy preserved (no cross-boundary
# optimisation, so the total is slightly larger than the flattened numbers).
load_rtl
synth_design -top scrv_core -part $part -mode out_of_context \
             -generic MON_EN=1 -flatten_hierarchy none
create_clock -name clk -period $period [get_ports clk]
report_utilization -hierarchical -file [file join $out core_mon1_breakdown_hier.rpt]
set brk [list \
  "u_dec (decoder + imm gen)"   [hier_row u_dec] \
  "u_rf (register file)"        [hier_row u_rf]  \
  "u_alu (ALU)"                 [hier_row u_alu] \
  "u_mon (RSU + ICM, novel)"    [hier_row u_mon] \
  "scrv_core total"             [hier_row scrv_core]]
close_design

# =============================================================================
# B) SoC: synth + place + route
# =============================================================================
foreach mon {0 1} {
  load_rtl
  synth_design -top scrv_soc -part $part -generic MON_EN=$mon -flatten_hierarchy rebuilt
  create_clock -name clk -period $period [get_ports clk]
  set ts [timing_numbers $period]
  report_timing_summary -file [file join $out soc_mon${mon}_synth_timing.rpt]

  opt_design
  place_design
  phys_opt_design
  route_design

  report_utilization               -file [file join $out soc_mon${mon}_route_utilization.rpt]
  report_utilization -hierarchical -file [file join $out soc_mon${mon}_route_utilization_hier.rpt]
  report_timing_summary -max_paths 5 -file [file join $out soc_mon${mon}_route_timing.rpt]
  report_timing -max_paths 1 -path_type full -input_pins \
                -file [file join $out soc_mon${mon}_critical_path.rpt]
  report_power -file [file join $out soc_mon${mon}_power.rpt]
  set u  [util_numbers]
  set tr [timing_numbers $period]
  set crow [hier_row u_core]
  lappend soc_rows [list $mon $u $ts $tr $crow]
  close_design
}

# =============================================================================
# summary.md
# =============================================================================
set fh [open [file join $out summary.md] w]
puts $fh "# SCRV synthesis / implementation summary\n"
puts $fh "Vivado [version -short], part `$part`, clock constraint $period ns ([format %.0f [expr {1000.0/$period}]] MHz target).\n"

puts $fh "## A) Core area - out-of-context synthesis\n"
puts $fh "| Configuration | LUTs | LUT as logic | LUT as memory (RF) | FFs | CARRY4 | F7 mux | DSP | BRAM |"
puts $fh "|---|---|---|---|---|---|---|---|---|"
foreach row $core_rows {
  lassign $row mon u
  puts $fh "| scrv_core MON_EN=$mon | [dict get $u lut] | [dict get $u lutlogic] | [dict get $u lutmem] | [dict get $u ff] | [dict get $u carry4] | [dict get $u f7] | [dict get $u dsp] | [dict get $u bram] |"
}
set u0 [lindex $core_rows 0 1]
set u1 [lindex $core_rows 1 1]
set dl [expr {[dict get $u1 lut] - [dict get $u0 lut]}]
set df [expr {[dict get $u1 ff]  - [dict get $u0 ff]}]
puts $fh ""
puts $fh "Self-check monitor (RSU + ICM) overhead: **+$dl LUTs ([format %.1f [expr {100.0*$dl/[dict get $u0 lut]}]] %), +$df FFs**.\n"

puts $fh "### Per-block breakdown (MON_EN=1, hierarchy preserved: -flatten_hierarchy none)\n"
puts $fh "| Block | Total LUTs | Logic LUTs | LUTRAMs | FFs |"
puts $fh "|---|---|---|---|---|"
foreach {name r} $brk {
  lassign $r tot logic lutram ff
  puts $fh "| $name | $tot | $logic | $lutram | $ff |"
}
puts $fh "\nThe remainder of the core total is datapath glue in scrv_core itself (PC logic, branch/target adders, LSU alignment, write-back mux)."

puts $fh "\n## B) SoC timing - core + 4 KB IMEM + 4 KB DMEM (distributed RAM), placed and routed\n"
puts $fh "| Configuration | Total LUTs | Core LUTs | FFs | WNS post-synth (ns) | Fmax post-synth (MHz) | WNS post-route (ns) | **Fmax post-route (MHz)** | Logic levels | Path delay (ns) |"
puts $fh "|---|---|---|---|---|---|---|---|---|---|"
foreach row $soc_rows {
  lassign $row mon u ts tr crow
  puts $fh "| scrv_soc MON_EN=$mon | [dict get $u lut] | [lindex $crow 0] | [dict get $u ff] | [dict get $ts wns] | [dict get $ts fmax] | [dict get $tr wns] | **[dict get $tr fmax]** | [dict get $tr levels] | [dict get $tr delay] |"
}
puts $fh ""
foreach row $soc_rows {
  lassign $row mon u ts tr crow
  puts $fh "* MON_EN=$mon critical path: `[dict get $tr start]` -> `[dict get $tr end]`"
}
puts $fh "\nFmax = 1000 / (T_clk - WNS). Full reports are in this folder (`*_route_timing.rpt`, `*_critical_path.rpt`, `*_power.rpt`)."
close $fh
puts "SCRV_SYNTH_DONE"
