/* Memory map of the certification tests (docs/SPEC.md, "Memory system").
 * Code goes to instruction RAM and data to data RAM. The framework asks for
 * .text.rvmodel after the data, so that its size cannot move the test's data;
 * with the data in its own region that holds in any order.
 *
 * Both regions are 256 KiB here, not 64: a few tests need more than the chip
 * has. run.py checks which ones and runs them on a simulator with 256 KiB
 * RAMs. The sizes must match memory.regions in sail.json. */
OUTPUT_ARCH("riscv")
ENTRY(rvtest_entry_point)

MEMORY
{
  imem (rwx) : ORIGIN = 0x00000000, LENGTH = 256K
  dmem (rw)  : ORIGIN = 0x10000000, LENGTH = 256K
}

PROVIDE(__stack_size = 4K);
PROVIDE(__num_harts = 1);

SECTIONS
{
  .text.init 0x00000000 : { *(.text.init) } > imem
  .text.rvtest  : { *(.text.rvtest .text.rvtest.*) } > imem
  .text.rvmodel : { *(.text.rvmodel .text.rvmodel.* .text .text.*) } > imem

  .rodata : { *(.rodata .rodata.* .srodata .srodata.*) } > dmem
  .data   : { *(.data .data.* .sdata .sdata.*) } > dmem
  .tohost : { *(.tohost) } > dmem
  .bss (NOLOAD) : ALIGN(16) {
    __bss_start = .;
    *(.sbss .sbss.* .bss .bss.* COMMON)
    . = ALIGN(16);
    __bss_end = .;
    __stack_bottom = .;
    . += __stack_size * __num_harts;
    __stack_top = .;
  } > dmem
  _end = .;
}
