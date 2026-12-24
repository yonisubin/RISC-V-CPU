/* Linker script for C programs using crt0.S.
 *
 * RAM is random at power-up and the bootloader only writes instruction RAM, so
 * everything a program needs is loaded there (LMA). crt0.S copies .rodata and
 * .data to data RAM, where they run (VMA). `objcopy -O binary` therefore gives
 * one flat image for address 0. */
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY {
  IMEM (rwx) : ORIGIN = 0x00000000, LENGTH = 64K
  DMEM (rw)  : ORIGIN = 0x10000000, LENGTH = 64K
}

__min_stack = DEFINED(__min_stack) ? __min_stack : 4K;

SECTIONS {
  .text : {
    KEEP(*(.text.init))
    *(.text .text.*)
    . = ALIGN(4);
  } > IMEM

  /* Copied by crt0.S in one go, a word at a time. */
  .data : ALIGN(8) {
    __data_start = .;
    *(.rodata .rodata.* .srodata .srodata.*)
    . = ALIGN(8);
    __data_rw_start = .;
    *(.data .data.*)
    . = ALIGN(8);
    __global_pointer$ = . + 0x800;
    *(.sdata .sdata.*)
    . = ALIGN(8);
    /* Thread-local data (picolibc's errno). One thread, so it is used in place. */
    __tls_base = .;
    *(.tdata .tdata.*)
    . = ALIGN(8);
    __data_end = .;
  } > DMEM AT > IMEM
  __data_load = LOADADDR(.data);

  .tbss (NOLOAD) : { *(.tbss .tbss.*) } > DMEM
  .bss (NOLOAD) : ALIGN(8) {
    __bss_start = .;
    . += SIZEOF(.tbss);
    *(.sbss .sbss.* .bss .bss.* COMMON)
    . = ALIGN(8);
    __bss_end = .;
  } > DMEM

  __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
  ASSERT(__bss_end + __min_stack <= __stack_top, "data RAM: no room for the stack")

  /DISCARD/ : { *(.comment .note.* .eh_frame*) }
}
