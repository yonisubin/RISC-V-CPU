/* Boot ROM. Code only: there is no RAM to rely on. */
OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY { ROM (rx) : ORIGIN = 0x00010000, LENGTH = 4K }
SECTIONS {
  .text : { KEEP(*(.text.init)) *(.text .text.*) } > ROM
  .bad : { *(.rodata .rodata.* .data .data.* .bss .bss.*) }
  ASSERT(SIZEOF(.bad) == 0, "the boot ROM holds code only")
  /DISCARD/ : { *(.comment .note.* .eh_frame* .riscv.attributes) }
}
