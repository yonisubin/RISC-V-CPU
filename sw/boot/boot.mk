# UART bootloader:
#   make -f sw/boot/boot.mk rom
# regenerates rtl/soc/boot_rom.sv, which is checked in so that synthesis does
# not need the compiler.
BUILD ?= build
CROSS ?= riscv64-unknown-elf-

BOOT_ELF := $(BUILD)/boot/boot.elf

.PHONY: rom
rom: $(BOOT_ELF)
	python3 sw/boot/mkrom.py $< rtl/soc/boot_rom.sv

$(BOOT_ELF): sw/boot/boot.S sw/boot/link.ld
	@mkdir -p $(@D)
	$(CROSS)gcc -march=rv32i_zifencei -mabi=ilp32 -nostdlib -nostartfiles \
	  -T sw/boot/link.ld -o $@ $<
