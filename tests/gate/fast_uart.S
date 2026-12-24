# Loaded first: sets the UART to 16 clocks per bit and restarts the boot ROM,
# which keeps that rate, so that a longer program loads in reasonable time.
    .section .text.init
    .globl _start
_start:
    li   t0, 0x20000000
    li   t1, 16
    sw   t1, 8(t0)
    li   t0, 0x00010000
    jr   t0
