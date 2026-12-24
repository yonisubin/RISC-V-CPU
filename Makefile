# Tools are installed by tools/setup.sh into $(RV_TOOLS).
RV_TOOLS ?= /opt/rv
export PATH := $(RV_TOOLS)/venv/bin:$(RV_TOOLS)/spike/bin:$(PATH)

BUILD  := build
CROSS  ?= riscv64-unknown-elf-
CFLAGS := -march=rv32im_zicsr_zifencei -mabi=ilp32 -nostdlib -nostartfiles -Wall -Wl,--no-warn-rwx-segments

CORE    := rtl/core/rv_pkg.sv $(filter-out rtl/core/rv_pkg.sv,$(wildcard rtl/core/*.sv))
SOC     := $(wildcard rtl/soc/*.sv)
RTL     := $(CORE) $(SOC) tb/sim/tb_top.sv
REF_RTL := $(filter-out rtl/core/core.sv rtl/core/fetch.sv,$(CORE)) $(wildcard tb/ref/*.sv)
HARNESS := tb/sim/sim_main.cpp tb/sim/elf_loader.h
SIM     := $(BUILD)/sim/Vtb_top
SIM_REF := $(BUILD)/sim-ref/Vtb_top

.PHONY: all lint unit sim smoke isa traps lockstep mutate test gds-smoke clean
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
ISA_SUITES ?= rv32ui
isa: $(SIM) $(SIM_REF)
	python3 tests/riscv-tests/run.py --cc $(CROSS)gcc --sim $(SIM) $(SIM_REF) \
	  --src $(RV_TOOLS)/src/riscv-tests --suite $(ISA_SUITES)

# Faulting instructions stop with the right cause
traps: $(SIM) $(SIM_REF)
	python3 tests/traps/run.py $(CROSS)gcc $(SIM) $(SIM_REF)

# Random programs compared with Spike, instruction by instruction
N ?= 1e6
SEED ?= 1
lockstep: $(SIM)
	python3 tests/lockstep/run.py --cc $(CROSS)gcc --sim $(SIM) --instructions $(N) --seed $(SEED)

# Plants bugs in copies of the design and checks that the tests notice
mutate:
	python3 tests/mutation/run.py

test: unit smoke isa traps lockstep

# Counter from RTL to GDSII; fails if any timing, DRC, LVS or antenna check does.
gds-smoke:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag smoke --overwrite asic/smoke/config.yaml
	python3 asic/check_signoff.py asic/smoke/runs/smoke

clean:
	rm -rf $(BUILD) asic/smoke/runs
