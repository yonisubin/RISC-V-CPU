# Tools are installed by tools/setup.sh into $(RV_TOOLS).
RV_TOOLS ?= /opt/rv
export PATH := $(RV_TOOLS)/venv/bin:$(RV_TOOLS)/spike/bin:$(PATH)

BUILD  := build
CROSS  ?= riscv64-unknown-elf-
CFLAGS := -march=rv32im_zicsr_zifencei -mabi=ilp32 -nostdlib -nostartfiles -Wall -Wl,--no-warn-rwx-segments

CORE    := rtl/core/rv_pkg.sv $(filter-out rtl/core/rv_pkg.sv,$(wildcard rtl/core/*.sv))
SOC     := $(wildcard rtl/soc/*.sv)
RTL     := $(CORE) $(filter-out rtl/soc/soc.sv,$(SOC)) tb/sim/tb_top.sv
REF_RTL := $(filter-out $(addprefix rtl/core/,core.sv fetch.sv csr.sv mul.sv div.sv),$(CORE)) $(wildcard tb/ref/*.sv)
HARNESS := tb/sim/sim_main.cpp tb/sim/elf_loader.h
SIM     := $(BUILD)/sim/Vtb_top
SIM_REF := $(BUILD)/sim-ref/Vtb_top

.PHONY: all lint unit sim smoke isa traps interrupts memory lockstep mutate coverage soc act4 synth gate drc-precheck-test test gds-smoke chip-rtl chip-route clean
all: lint test

lint:
	verilator --lint-only -Wall --top-module tb_top $(RTL)
	verilator --lint-only -Wall --top-module tb_top $(REF_RTL)
	verilator --lint-only -Wall asic/smoke/counter.sv

unit:
	python3 -m pytest -q -n auto tb/unit/test_units.py

# $(call verilate,output directory,sources,C++ flags)
OPT ?= -O2
define verilate
	@mkdir -p $(1)
	verilator --cc --exe --build -j 2 -Wall $(VERILATOR_FLAGS) --assert --trace-vcd -O3 \
	  --top-module tb_top --Mdir $(1) -CFLAGS "-std=c++17 $(OPT) $(3)" \
	  $(2) $(abspath tb/sim/sim_main.cpp)
endef

sim: $(SIM) $(SIM_REF)
$(SIM): $(RTL) $(HARNESS) Makefile
	$(call verilate,$(@D),$(RTL),)
$(SIM_REF): $(REF_RTL) $(HARNESS) Makefile
	$(call verilate,$(@D),$(REF_RTL),-DREFERENCE_CORE)

$(BUILD)/smoke.elf: sw/smoke/smoke.S sw/common/link.ld
	@mkdir -p $(@D)
	$(CROSS)gcc $(CFLAGS) -T sw/common/link.ld -o $@ $<

smoke: $(SIM) $(SIM_REF) $(BUILD)/smoke.elf
	$(SIM) $(BUILD)/smoke.elf
	$(if $(SIM_REF),$(SIM_REF) $(BUILD)/smoke.elf)

# Official instruction tests
ISA_SUITES ?= rv32ui rv32um rv32mi
RUN_ISA = python3 tests/riscv-tests/run.py --cc $(CROSS)gcc --src $(RV_TOOLS)/src/riscv-tests
isa: $(SIM) $(SIM_REF)
	$(RUN_ISA) --sim $(SIM) --suite $(ISA_SUITES)
	$(if $(SIM_REF),$(RUN_ISA) --sim $(SIM_REF) --suite rv32ui --reduced)

# Faulting instructions stop with the right cause
traps: $(SIM) $(SIM_REF)
	python3 tests/traps/run.py $(CROSS)gcc $(SIM) $(SIM_REF)

# Directed programs, run with and without wait states: interrupts from the CLINT,
# WFI and vectoring; memory boundaries, forwarded addresses and multiplies in a row
$(BUILD)/interrupts.elf: tests/interrupts/interrupts.S tests/riscv-tests/link.ld
$(BUILD)/memory.elf: tests/memory/memory.S tests/riscv-tests/link.ld rtl/soc/boot_rom.sv
rom_word = 0x$(shell sed -n "s/.*10'h00$1: rdata_o = 32'h\([0-9a-f]*\);/\1/p" rtl/soc/boot_rom.sv)
$(BUILD)/memory.elf: CFLAGS += -DROM_WORD0=$(call rom_word,0) -DROM_WORD1=$(call rom_word,1)
$(BUILD)/interrupts.elf $(BUILD)/memory.elf:
	@mkdir -p $(@D)
	$(CROSS)gcc $(CFLAGS) -T tests/riscv-tests/link.ld -Wl,--defsym=DATA_BASE=0x10000000 -o $@ $<
interrupts memory: %: $(SIM) $(BUILD)/%.elf
	$(SIM) $(BUILD)/$@.elf
	for seed in 1 2 3 4 5; do $(SIM) --mmio-wait --seed $$seed $(BUILD)/$@.elf || exit 1; done

# Random programs compared with Spike, instruction by instruction
N ?= 1e6
SEED ?= 1
lockstep: $(SIM)
	python3 tests/lockstep/run.py --cc $(CROSS)gcc --sim $(SIM) --instructions $(N) --seed $(SEED)

# Fails if the random programs executed any hazard case fewer than 10 times
coverage: $(SIM)
	rm -f $(BUILD)/lockstep/seed*.log
	python3 tests/lockstep/run.py --cc $(CROSS)gcc --sim $(SIM) --instructions $(N) --seed $(SEED) --keep-logs
	python3 tests/random/coverage.py --m --csr $(BUILD)/lockstep/seed*.log
	rm -f $(BUILD)/lockstep/seed*.log

# Plants bugs in copies of the design and checks that the tests notice
mutate:
	python3 tests/mutation/run.py

# Boots the SoC from ROM and loads a program over its UART
soc:
	python3 -m pytest -q -n 2 tb/soc/test_soc.py

# Official architecture certification tests; needs tests/act4/setup.sh
act4:
	tests/act4/build_sim.sh
	tests/act4/run.py --sim $(BUILD)/act4/sim/Vtb_top --sim-large $(BUILD)/act4/sim-256k/Vtb_top

test: unit soc smoke isa traps interrupts memory coverage

# Simulates the synthesised gates with the PDK's cell and RAM models, from random
# power-up states. NETLIST takes a flat netlist from the layout flow instead.
gate:
	python3 tests/gate/run.py -j 2 $(if $(NETLIST),--netlist $(NETLIST)) $(GATE_ARGS)

# Compares the fast filler pre-check (tests/drc) with the PDK's own rules on
# layouts with planted errors.
drc-precheck-test:
	python3 tests/drc/test_fast_filler.py

# Counter from RTL to GDSII; fails if any timing, DRC, LVS or antenna check does.
gds-smoke:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag smoke --overwrite asic/smoke/config.yaml
	python3 asic/check_signoff.py asic/smoke/runs/smoke

# Core area and timing before layout; fails if setup is not met at 50 MHz
synth:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag synth --overwrite --to OpenROAD.STAPrePNR asic/core/config.yaml
	python3 asic/report_synth.py asic/core/runs/synth

# The chip as it is laid out: with the pads and SRAM macros, which need the PDK
PDK_REF  := $(RV_TOOLS)/pdk/ihp-sg13g2/libs.ref
CHIP_RTL := $(CORE) $(filter-out rtl/soc/sram_wrap.sv,$(SOC)) rtl/tech/sram_wrap.sv rtl/tech/chip.sv
PDK_V    := $(PDK_REF)/sg13g2_io/verilog/sg13g2_io.v \
            $(addprefix $(PDK_REF)/sg13g2_sram/verilog/RM_IHPSG13_1P_,2048x32_c2_bm_bist.v core_behavioral_bm_bist.v)
chip-rtl:
	verilator --lint-only -Wall --no-timing -DFUNCTIONAL --top-module chip asic/chip/lint.vlt $(CHIP_RTL) $(PDK_V)
	python3 -m pytest -q asic/tests/test_sram_macro.py

# First pass of the chip's layout, up to routing. The finished chip needs the
# steps after it in asic/README.md.
chip-route:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag chip --overwrite --to OpenROAD.DetailedRouting asic/chip/config.yaml

clean:
	rm -rf $(BUILD) asic/smoke/runs asic/core/runs asic/chip/runs

include sw/sw.mk
include tests/formal/formal.mk
