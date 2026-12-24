# UART bootloader, runs from the boot ROM at reset. It uses registers only, as
# RAM contents are random at power-up.
#
# The host sends frames; all numbers are little-endian:
#
#   0xA5 | address (4) | length (4) | payload (length bytes) | CRC-32 (4)
#
# The CRC is the usual one (zlib, Ethernet) over address, length and payload.
# The payload goes to any place in instruction or data RAM. A frame of length 0
# ends the load: the loader replies, then jumps to 0x0000_0000.
#
# The loader sends one byte at a time:
#
#   'R'  ready, once after reset
#   'K'  frame accepted
#   'E'  frame rejected: bad address range, bad CRC, or a gap of more than
#        about 10,000 bit times in the middle of it. It is sent only once
#        the line has gone quiet, so the host can resend straight away. Part of
#        the payload may already be in RAM.
#
# The host must wait for the reply before it sends the next frame. Bytes
# between frames other than 0xA5 are ignored.
    .equ UART, 0x20000000
    .equ DATA, 0x0
    .equ STATUS, 0x4
    .equ DIV, 0x8
    .equ SYNC, 0xA5
    .equ CRC_POLY, 0xEDB88320
    .equ CRC_RESIDUE, 0xDEBB20E3   # CRC state after a good frame and its CRC

# s0 UART base, s1 CRC polynomial, s2 CRC state, s3 timeout in polls,
# s4 address, s5 length, s6 bytes left, s7 link for getw
    .section .text.init
    .globl _start
_start:
    li   s0, UART
    li   s1, CRC_POLY
    lw   s3, DIV(s0)
    slli s3, s3, 10          # a poll takes about 10 cycles
    li   a0, 'R'
reply:
    jal  putc

hunt:
    jal  poll
    beqz a0, hunt
    lw   a0, DATA(s0)
    li   t0, SYNC
    bne  a0, t0, hunt

    li   s2, -1
    jal  getw
    mv   s4, a1
    jal  getw
    mv   s5, a1

    li   t0, 0xEFFF0000      # only 0x0000xxxx and 0x1000xxxx are RAM
    and  t0, t0, s4
    bnez t0, reject
    slli t0, s4, 16
    srli t0, t0, 16
    li   t1, 0x10000
    sub  t1, t1, t0
    bltu t1, s5, reject      # runs past the end of the RAM

    mv   s6, s5
payload:
    beqz s6, check
    jal  getc
    sb   a0, 0(s4)
    addi s4, s4, 1
    addi s6, s6, -1
    j    payload

check:
    jal  getw
    li   t0, CRC_RESIDUE
    bne  s2, t0, reject
    li   a0, 'K'
    bnez s5, reply
    jal  putc
1:  lw   t0, STATUS(s0)      # let the reply leave before the program starts
    andi t0, t0, 2
    beqz t0, 1b
    fence.i
    jr   zero

# Discard input until nothing has arrived for one timeout.
reject:
    mv   t2, s3
1:  jal  poll
    bnez a0, 2f
    addi t2, t2, -1
    bnez t2, 1b
    li   a0, 'E'
    j    reply
2:  lw   a0, DATA(s0)
    j    reject

# a0 = 1 if a byte is waiting
poll:
    lw   a0, STATUS(s0)
    andi a0, a0, 1
    ret

# Send a0.
putc:
    lw   t0, STATUS(s0)
    andi t0, t0, 2
    beqz t0, putc
    sw   a0, DATA(s0)
    ret

# Receive a byte into a0 and add it to the CRC. Does not return on timeout.
getc:
    mv   t2, s3
1:  lw   t0, STATUS(s0)
    andi t0, t0, 1
    bnez t0, 2f
    addi t2, t2, -1
    bnez t2, 1b
    j    reject
2:  lw   a0, DATA(s0)
    xor  s2, s2, a0
    li   t0, 8
3:  andi t1, s2, 1
    neg  t1, t1
    and  t1, t1, s1
    srli s2, s2, 1
    xor  s2, s2, t1
    addi t0, t0, -1
    bnez t0, 3b
    ret

# Receive a word into a1.
getw:
    mv   s7, ra
    li   t3, 4
1:  jal  getc
    srli a1, a1, 8
    slli a0, a0, 24
    or   a1, a1, a0
    addi t3, t3, -1
    bnez t3, 1b
    jr   s7
