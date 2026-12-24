# Tools are installed by tools/setup.sh into $(RV_TOOLS).
RV_TOOLS ?= /opt/rv
export PATH := $(RV_TOOLS)/venv/bin:$(RV_TOOLS)/spike/bin:$(PATH)

BUILD  := build
CROSS  ?= riscv64-unknown-elf-
CFLAGS := -march=rv32im_zicsr_zifencei -mabi=ilp32 -nostdlib -nostartfiles -Wall -Wl,--no-warn-rwx-segments

CORE    := rtl/core/rv_pkg.sv $(filter-out rtl/core/rv_pkg.sv,$(wildcard rtl/core/*.sv))
SOC     := $(wildcard rtl/soc/*.sv)
TB      := $(wildcard tb/ref/*.sv) tb/sim/tb_top.sv
SIM     := $(BUILD)/sim/Vtb_top

.PHONY: all lint unit sim smoke isa traps test gds-smoke clean
all: lint test

lint:
	verilator --lint-only -Wall --top-module tb_top $(CORE) $(TB)
	verilator --lint-only -Wall --top-module sram_wrap $(SOC)
	verilator --lint-only -Wall asic/smoke/counter.sv

unit:
	python3 -m pytest -q -n auto tb/unit/test_units.py

sim: $(SIM)
$(SIM): $(CORE) $(TB) tb/sim/sim_main.cpp tb/sim/elf_loader.h Makefile
	@mkdir -p $(@D)
	verilator --cc --exe --build -j 2 -Wall --assert --trace-vcd -O3 \
	  --top-module tb_top --Mdir $(BUILD)/sim -CFLAGS "-std=c++17 -O2" \
	  $(CORE) $(TB) $(abspath tb/sim/sim_main.cpp)

$(BUILD)/smoke.elf: sw/smoke/smoke.S sw/common/link.ld
	@mkdir -p $(@D)
	$(CROSS)gcc $(CFLAGS) -T sw/common/link.ld -o $@ $<

smoke: $(SIM) $(BUILD)/smoke.elf
	$(SIM) $(BUILD)/smoke.elf

# Official instruction tests
ISA_SUITES ?= rv32ui
isa: $(SIM)
	python3 tests/riscv-tests/run.py --cc $(CROSS)gcc --sim $(SIM) \
	  --src $(RV_TOOLS)/src/riscv-tests $(ISA_SUITES)

# Faulting instructions stop with the right cause
traps: $(SIM)
	python3 tests/traps/run.py $(SIM) $(CROSS)gcc

test: unit smoke isa traps

# Counter from RTL to GDSII; fails if any timing, DRC, LVS or antenna check does.
gds-smoke:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag smoke --overwrite asic/smoke/config.yaml
	python3 asic/check_signoff.py asic/smoke/runs/smoke

clean:
	rm -rf $(BUILD) asic/smoke/runs
