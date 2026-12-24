# Checks the toolchain, linker script, ELF loader and simulator together:
# byte, half and word data in data RAM must arrive intact, and a stack slot must
# hold what is written to it. Reports through tohost like riscv-tests.
    .macro expect reg, value, num
    li   gp, \num
    li   t6, \value
    bne  \reg, t6, fail
    .endm

    .section .text.init
    .globl _start
_start:
    la   s0, words
    lw   t1, 0(s0)
    expect t1, 0xdeadbeef, 1
    lw   t1, 4(s0)
    expect t1, 0x01234567, 2
    lhu  t1, 8(s0)
    expect t1, 0xcafe, 3
    lb   t1, 12(s0)
    expect t1, -3, 4

    la   sp, __stack_top
    li   t0, 0x5aa5c33c
    sw   t0, -4(sp)
    lw   t1, -4(sp)
    expect t1, 0x5aa5c33c, 5

    li   t0, 1
    j    report
fail:
    slli t0, gp, 1
    ori  t0, t0, 1
report:
    la   t1, tohost
    sw   t0, 0(t1)
1:  j    1b

    .data
words:  .word 0xdeadbeef, 0x01234567
halves: .half 0xcafe
bytes:  .byte 1, 2, -3
    .balign 4
    .globl tohost
tohost: .word 0
