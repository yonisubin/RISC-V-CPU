# Power grid. LibreLane's default grid, plus Metal5 straps over every SRAM.
#
# The SRAM's supply pins are vertical Metal4 bars. TopMetal1 straps are vertical
# too, so horizontal Metal5 straps join the two.
source $::env(SCRIPTS_DIR)/openroad/common/pdn_cfg.tcl

define_pdn_grid -macro -cells RM_IHPSG13_1P_2048x32_c2_bm_bist \
    -name sram -starts_with POWER
add_pdn_stripe -grid sram -layer Metal5 \
    -width 2.81 -pitch 11.24 -offset 2.81 -spacing 2.81 \
    -nets "VSS VDD" -starts_with POWER
add_pdn_connect -grid sram -layers "Metal4 Metal5"
add_pdn_connect -grid sram -layers "Metal5 TopMetal1"
