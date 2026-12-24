# Makes a view of the SRAM for Magic with only the outline from IHP's LEF.
#
#   TECH_LEF=... SRAM_LEF=... OUT_DIR=... magic -dnull -noconsole \
#     -rcfile .../libs.tech/magic/ihp-sg13g2.magicrc sram_outline.tcl
drc off
crashbackups disable
locking disable
lef read $::env(TECH_LEF)
lef read $::env(SRAM_LEF)
set name [file rootname [file tail $::env(SRAM_LEF)]]
load $name
property LEFview true
save $::env(OUT_DIR)/$name
quit -noprompt
