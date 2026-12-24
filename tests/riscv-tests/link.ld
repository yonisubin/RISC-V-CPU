/* DATA_BASE is set on the command line, so each test can keep its data in
   either RAM. */
OUTPUT_ARCH(riscv)
ENTRY(_start)

SECTIONS {
  . = 0x00000000;
  .text   : { *(.text.init) *(.text .text.*) }
  . = DEFINED(DATA_BASE) ? DATA_BASE : ALIGN(64);
  .tohost : { *(.tohost) }
  .data   : { *(.data .data.*) *(.sdata .sdata.*) *(.rodata .rodata.*) }
  .bss    : { *(.sbss .sbss.*) *(.bss .bss.*) }
}
