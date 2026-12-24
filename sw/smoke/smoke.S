# Exercises the toolchain, linker script and ELF loader: code in instruction
# RAM and byte, half and word data in data RAM.
    .section .text.init
    .globl _start
_start:
    la   t0, words
    lw   t1, 0(t0)
    la   sp, __stack_top
1:  j    1b

    .data
words:  .word 0xdeadbeef, 0x01234567
halves: .half 0xcafe
bytes:  .byte 1, 2, 3
