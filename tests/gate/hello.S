# Prints a line and reports a pass. Small enough to load over the serial pin at
# 434 clocks per bit in an event-driven simulator.
    .section .text.init
    .globl _start
_start:
    li   s0, 0x20000000      # UART
    la   s1, text
1:  lbu  a0, 0(s1)
    beqz a0, 3f
2:  lw   t0, 4(s0)           # STATUS
    andi t0, t0, 2           # TX_READY
    beqz t0, 2b
    sw   a0, 0(s0)
    addi s1, s1, 1
    j    1b
3:  la   t0, tohost
    li   t1, 1
    sw   t1, 0(t0)
4:  j    4b
text:
    .asciz "hello world\r\n"

    .section .tohost, "aw", @nobits
    .balign 4
    .globl tohost
tohost: .space 4
