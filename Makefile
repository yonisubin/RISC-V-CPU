# Tools are installed by tools/setup.sh into $(RV_TOOLS).
RV_TOOLS ?= /opt/rv
export PATH := $(RV_TOOLS)/venv/bin:$(RV_TOOLS)/spike/bin:$(PATH)

BUILD  := build
CROSS  ?= riscv64-unknown-elf-
CFLAGS := -march=rv32im_zicsr_zifencei -mabi=ilp32 -nostdlib -nostartfiles -Wall -Wl,--no-warn-rwx-segments

RTL     := $(wildcard rtl/core/*.sv rtl/soc/*.sv)
SIM_SRC := $(wildcard tb/sim/*)
SIM     := $(BUILD)/sim/Vtb_top

.PHONY: all lint unit sim smoke test gds-smoke clean
all: lint test

lint:
	verilator --lint-only -Wall --top-module tb_top $(RTL) tb/sim/tb_top.sv
	verilator --lint-only -Wall asic/smoke/counter.sv

unit:
	python3 -m pytest -q tb/unit/test_units.py

sim: $(SIM)
$(SIM): $(RTL) $(SIM_SRC) Makefile
	@mkdir -p $(@D)
	verilator --cc --exe --build -j 2 -Wall --assert --trace-vcd \
	  --top-module tb_top --Mdir $(BUILD)/sim -CFLAGS "-std=c++17 -O2 -Wall" \
	  $(RTL) tb/sim/tb_top.sv $(abspath tb/sim/sim_main.cpp)

$(BUILD)/smoke.elf: sw/smoke/smoke.S sw/common/link.ld
	@mkdir -p $(@D)
	$(CROSS)gcc $(CFLAGS) -T sw/common/link.ld -o $@ $<

smoke: $(SIM) $(BUILD)/smoke.elf
	$(SIM) $(BUILD)/smoke.elf

test: unit smoke

# Counter from RTL to GDSII; fails if any timing, DRC, LVS or antenna check does.
gds-smoke:
	librelane --manual-pdk --pdk-root $(RV_TOOLS)/pdk --pdk ihp-sg13g2 \
	  --run-tag smoke --overwrite asic/smoke/config.yaml
	python3 asic/check_signoff.py asic/smoke/runs/smoke

clean:
	rm -rf $(BUILD) asic/smoke/runs
