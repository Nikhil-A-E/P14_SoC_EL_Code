# ============================================================================
# create_project.tcl - Vivado GUI project for waveform debugging of SCRV
# ----------------------------------------------------------------------------
#   1) python tools/run_regression.py          (assembles the test programs)
#   2) vivado -mode gui -source sim/create_project.tcl
#   3) Flow Navigator -> Run Simulation -> Run Behavioral Simulation
#
# The behavioural simulation runs tb_soc on sim/demo.lst (CRC-32 program by
# default).  Edit demo.lst to pick another program, or point TESTLIST at
# build/xsim/tests.lst to run the full suite.
# Batch use:  vivado -mode batch -source sim/create_project.tcl -tclargs run
# ============================================================================
set root [file normalize [file join [file dirname [info script]] ..]]
set proj [file join $root build vivado_gui]

create_project scrv $proj -part xc7a35tcpg236-1 -force

foreach f {scrv_pkg.sv scrv_alu.sv scrv_regfile.sv scrv_decoder.sv scrv_monitor.sv scrv_core.sv scrv_soc.sv} {
  add_files -norecurse [file join $root rtl $f]
}
set_property top scrv_soc [current_fileset]
add_files -fileset constrs_1 -norecurse [file join $root constraints scrv_soc.xdc]

add_files -fileset sim_1 -norecurse [glob [file join $root tb *.sv]]
set_property top tb_soc [get_filesets sim_1]
set_property top_lib xil_defaultlib [get_filesets sim_1]

# one-program list used by the GUI simulation
set demo [file join $root sim demo.lst]
if {![file exists $demo]} {
  set fh [open $demo w]
  puts $fh "a04_crc32 $root/build/sw/a04_crc32.imem.hex $root/build/sw/a04_crc32.dmem.hex 50000"
  close $fh
}
set simout [file join $root build vivado_gui out]
file mkdir $simout
set_property -name {xsim.simulate.runtime} -value {all} -objects [get_filesets sim_1]
# quotes matter: inside Vivado's generated simulate.bat, cmd.exe would split
# an unquoted TESTLIST=C:/... at the '=' sign
set_property -name {xsim.simulate.xsim.more_options} \
             -value "-testplusarg \"TESTLIST=$demo\" -testplusarg \"OUTDIR=$simout\"" \
             -objects [get_filesets sim_1]
update_compile_order -fileset sources_1
update_compile_order -fileset sim_1

if {$argc >= 1 && [lindex $argv 0] eq "run"} {
  launch_simulation
  puts "SCRV_PROJECT_SIM_DONE"
}
