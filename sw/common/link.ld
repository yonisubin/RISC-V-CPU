/* Memory map from docs/SPEC.md. Programs start at the base of instruction RAM. */
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY {
  IMEM (rwx) : ORIGIN = 0x00000000, LENGTH = 64K
  DMEM (rw)  : ORIGIN = 0x10000000, LENGTH = 64K
}

SECTIONS {
  .text   : { KEEP(*(.text.init)) *(.text .text.*) } > IMEM
  .rodata : { *(.rodata .rodata.* .srodata .srodata.*) } > DMEM
  .data   : { *(.data .data.*) __global_pointer$ = . + 0x800; *(.sdata .sdata.*) } > DMEM
  .bss (NOLOAD) : ALIGN(4) {
    __bss_start = .;
    *(.sbss .sbss.* .bss .bss.* COMMON)
    . = ALIGN(4);
    __bss_end = .;
  } > DMEM
  __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
  /DISCARD/ : { *(.comment .note.* .eh_frame*) }
}
