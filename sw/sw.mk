# C programs and benchmarks. Included by the main Makefile, or used on its own:
#   make -f sw/sw.mk coremark
#
#   sw              build everything for SW_MARCH
#   run-hello, run-coremark, run-dhrystone     build and run in the simulator
#
# Settings:
#   SW_MARCH             rv32im_zicsr_zifencei; rv32i builds without CSR access
#                        or a cycle counter, for the single-cycle simulator
#   SW_CONSOLE           sim (retire trace, no peripheral) or uart
#   COREMARK_ITERATIONS  default 10 is a quick check. A valid score needs at
#                        least 10 s, or 500 million cycles at 50 MHz: use 1800,
#                        which is over 500 million instructions
#   COREMARK_RUN         PERFORMANCE or VALIDATION; a valid result needs both
#   DHRY_RUNS            number of Dhrystone runs; 300000 takes over 2 s at 50 MHz
# The ISA, console, iteration and run counts are part of the output names. After
# changing SW_CPU_HZ or an *_OPT setting, remove $(BUILD)/sw first.
RV_TOOLS ?= /opt/rv
BUILD    ?= build
CROSS    ?= riscv64-unknown-elf-
SIM      ?= $(BUILD)/sim/Vtb_top

SW_MARCH      ?= rv32im_zicsr_zifencei
SW_CONSOLE    ?= sim
SW_CPU_HZ     ?= 50000000
SW_OPT        ?= -O2
SW_MAX_CYCLES ?= 2000000000

COREMARK_ITERATIONS ?= 10
COREMARK_RUN        ?= PERFORMANCE
COREMARK_OPT        ?= -O3 -funroll-loops
DHRY_RUNS           ?= 2000
# No inlining and separate compilation, as the Dhrystone rules ask.
DHRY_OPT            ?= -O2 -fno-inline

COREMARK_URL ?= https://github.com/eembc/coremark
COREMARK_REV := 96a71e474305e2ba177bcc5427a46f5429582bc8
COREMARK_SRC ?= $(BUILD)/src/coremark
# Fetched at a pinned revision by tools/setup.sh
DHRY_SRC     ?= $(RV_TOOLS)/src/riscv-tests/benchmarks/dhrystone

SW_OUT := $(BUILD)/sw/$(SW_MARCH)-$(SW_CONSOLE)
SW_CC  := $(CROSS)gcc --specs=picolibc.specs --picolibc-buildtype=release
# Only what changes the generated code; CoreMark reports it with the score.
SW_ARCH   := -march=$(SW_MARCH) -mabi=ilp32
SW_CFLAGS := $(SW_ARCH) -Wall -ffunction-sections -fdata-sections \
             -DCPU_HZ=$(SW_CPU_HZ) $(if $(filter uart,$(SW_CONSOLE)),-DCONSOLE_UART) -Isw/common
SW_LDFLAGS := $(SW_ARCH) -nostartfiles -T sw/common/c.ld -Wl,--no-warn-rwx-segments
SW_RT     := $(SW_OUT)/crt0.o $(SW_OUT)/console.o
SW_DEPS   := $(wildcard sw/common/*) sw/sw.mk

HELLO     := $(SW_OUT)/hello.elf
COREMARK  := $(SW_OUT)/coremark-$(COREMARK_RUN)-$(COREMARK_ITERATIONS).elf
DHRYSTONE := $(SW_OUT)/dhrystone-$(DHRY_RUNS).elf

.PHONY: sw hello coremark dhrystone run-hello run-coremark run-dhrystone
sw: hello coremark dhrystone
hello: $(HELLO)
coremark: $(COREMARK)
dhrystone: $(DHRYSTONE)

$(SW_OUT)/crt0.o: sw/common/crt0.S $(SW_DEPS)
	@mkdir -p $(@D)
	$(SW_CC) $(SW_CFLAGS) -c -o $@ $<

$(SW_OUT)/console.o: sw/common/console.c $(SW_DEPS)
	@mkdir -p $(@D)
	$(SW_CC) $(SW_CFLAGS) $(SW_OPT) -c -o $@ $<

# Links $^ (objects and C files) and writes the image for the bootloader.
define SW_LINK
$(SW_CC) $(SW_LDFLAGS) -o $@ $(filter %.o,$^)
$(CROSS)objcopy -O binary $@ $(@:.elf=.bin)
$(CROSS)size $@
endef

$(SW_OUT)/hello.o: sw/hello/hello.c $(SW_DEPS)
	@mkdir -p $(@D)
	$(SW_CC) $(SW_CFLAGS) $(SW_OPT) -c -o $@ $<
$(HELLO): $(SW_RT) $(SW_OUT)/hello.o
	$(SW_LINK)

# CoreMark: upstream files, checked against EEMBC's own checksums.
COREMARK_FILES := core_list_join core_main core_matrix core_state core_util
COREMARK_OBJ   := $(COREMARK:.elf=.obj)
COREMARK_FLAGS := $(COREMARK_OPT) $(SW_ARCH)

$(COREMARK_SRC)/.checked:
	@mkdir -p $(@D)
	[ -d $(@D)/.git ] || git init -q $(@D)
	git -C $(@D) fetch -q --depth 1 $(COREMARK_URL) $(COREMARK_REV)
	git -C $(@D) checkout -q FETCH_HEAD
	cd $(@D) && md5sum -c --quiet coremark.md5
	touch $@

$(COREMARK): $(SW_RT) $(COREMARK_SRC)/.checked $(wildcard sw/coremark/*)
	@mkdir -p $(COREMARK_OBJ)
	for f in $(COREMARK_FILES:%=$(COREMARK_SRC)/%.c) sw/coremark/core_portme.c; do \
	  $(SW_CC) $(SW_CFLAGS) $(COREMARK_OPT) -Isw/coremark -I$(COREMARK_SRC) \
	    -DITERATIONS=$(COREMARK_ITERATIONS) -D$(COREMARK_RUN)_RUN=1 \
	    -DCOMPILER_FLAGS='"$(COREMARK_FLAGS)"' \
	    -c -o $(COREMARK_OBJ)/$$(basename $$f .c).o $$f || exit 1; done
	$(SW_CC) $(SW_LDFLAGS) -o $@ $(SW_RT) $(COREMARK_OBJ)/*.o
	$(CROSS)objcopy -O binary $@ $(@:.elf=.bin)
	$(CROSS)size $@

DHRY_CFLAGS := $(SW_CFLAGS) $(DHRY_OPT) -std=gnu89 -Wno-implicit-int -Wno-return-type \
               -Wno-implicit-function-declaration -Wno-maybe-uninitialized \
               -DDHRY_RUNS=$(DHRY_RUNS) -Isw/dhrystone -I$(DHRY_SRC)
$(DHRYSTONE:.elf=-port.o): sw/dhrystone/dhry_port.c sw/dhrystone/util.h $(SW_DEPS)
	@mkdir -p $(@D)
	$(SW_CC) $(DHRY_CFLAGS) -c -o $@ $<
$(DHRYSTONE:.elf=-lib.o): $(DHRY_SRC)/dhrystone.c $(SW_DEPS)
	@mkdir -p $(@D)
	$(SW_CC) $(DHRY_CFLAGS) -c -o $@ $<
$(DHRYSTONE): $(SW_RT) $(DHRYSTONE:.elf=-port.o) $(DHRYSTONE:.elf=-lib.o)
	$(SW_LINK)

SW_RUN = python3 sw/tools/simcon.py --nm $(CROSS)nm $(SIM) $< --max-cycles $(SW_MAX_CYCLES)
run-hello: $(HELLO) $(SIM)
	$(SW_RUN)
run-coremark: $(COREMARK) $(SIM)
	$(SW_RUN)
run-dhrystone: $(DHRYSTONE) $(SIM)
	$(SW_RUN)
