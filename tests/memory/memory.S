# Directed tests of address calculation, memory boundaries and back-to-back
# multiplies. A failing check reports its number through tohost.
#
# ROM_WORD0 and ROM_WORD1 come from boot_rom.sv, see the Makefile.
#
# The handler sets s0 to mcause and s1 to mtval, then skips the instruction.
        .option norelax
        .globl _start, tohost
        .equ IRAM_LAST, 0x0000fffc
        .equ ROM, 0x00010000
        .equ ROM_LAST, 0x00010ffc
        .equ DRAM, 0x10000000
        .equ MTIMECMP, 0x02004000

        .macro check num, reg, value
        li gp, \num
        li t6, \value
        bne \reg, t6, fail
        .endm
        # Runs one access and checks its cause (-1: none) and address.
        .macro access num, op, base, offset, cause
        li s0, -1
        li s1, \base + \offset
        li t0, \base
        \op t1, \offset(t0)
        check \num, s0, \cause
        check \num, s1, \base + \offset
        .endm

        .section .text.init
_start: la t0, handler
        csrw mtvec, t0
        li s2, 0x12345678
        li s3, 0x9abcdef0

# 1-9: both sides of every boundary, also reached with a negative offset.
        access 1, lw, IRAM_LAST, 0, -1
        access 2, lw, IRAM_LAST, 4, -1          # first word of the ROM
        access 3, lw, ROM, -4, -1
        access 4, lw, ROM_LAST, 0, -1
        access 5, lw, ROM_LAST, 4, 5
        access 6, sw, ROM_LAST, 4, 7
        access 7, lw, DRAM, -4, 5
        access 8, sw, DRAM, -4, 7
        access 9, lw, DRAM + 0xfffc, 4, 5

# 10-15: a store to the ROM faults and changes neither RAM.
        lw s4, 0(x0)
        li t0, DRAM
        sw s2, 0(t0)
        access 10, sw, ROM, 0, 7
        access 11, sh, ROM, 2, 7
        access 12, sb, ROM, 1, 7
        lw t1, 0(x0)
        li gp, 13
        bne t1, s4, fail
        li t0, DRAM
        lw t1, 0(t0)
        check 14, t1, 0x12345678
        li t0, IRAM_LAST
        sw s3, 0(t0)
        lw t1, 4(t0)                            # ROM, then RAM, then ROM
        lw t2, 0(t0)
        lw t3, 4(t0)
        check 15, t2, 0x9abcdef0
        check 15, t1, ROM_WORD0
        check 15, t3, ROM_WORD0

# 16-19: the base register comes from the instruction one or two ahead, and rs2
# must not disturb the address.
        .macro forwarded num, gap
        li a0, DRAM + 0x100
        li a1, 0x40
        sw s2, 0x44(a0)
        sw s3, 0x48(a0)
        add t0, a0, a1
        .rept \gap
        nop
        .endr
        lw t1, 4(t0)
        check \num, t1, 0x12345678
        li t0, 0
        add t0, a0, a1
        .rept \gap
        nop
        .endr
        sw t0, 8(t0)
        lw t1, 0x48(a0)
        li gp, \num
        bne t1, t0, fail
        li gp, \num + 1
        la a2, over\@ + 8
        li t0, 0
        addi t0, a2, 4
        .rept \gap
        nop
        .endr
        jalr a3, -12(t0)
back\@: j fail
over\@: la t1, back\@
        bne a3, t1, fail
        .endm
        forwarded 16, 0
        forwarded 18, 1

# 20-21: multiplies in a row, each using the one before, without and with a
# peripheral access in MEM that may have to wait.
        .macro multiplies num, first
        li t0, 3
        li t2, 0
        li a0, MTIMECMP
        \first
        mul t1, t0, t0                          # 9
        mul t1, t1, t0                          # 27
        mulhu t2, s3, s3                        # 0x5d87c790
        mul t1, t1, t1                          # 729
        check \num, t1, 729
        check \num, t2, 0x5d87c790
        .endm
        multiplies 20, "nop"
        multiplies 21, "sw s2, 0(a0)"

# 22-24: loads from the ROM and both RAMs in a row, and parts of a ROM word.
        li a0, ROM
        li a1, IRAM_LAST
        li a2, DRAM
        lw t0, 0(a0)
        lw t1, 0(a1)
        lw t2, 0(a2)
        lw t3, 4(a0)
        check 22, t0, ROM_WORD0
        check 22, t1, 0x9abcdef0
        check 22, t2, 0x12345678
        check 22, t3, ROM_WORD1
        lbu t0, 3(a0)
        lh t1, 6(a0)
        check 23, t0, ROM_WORD0 >> 24
        check 24, t1, ((ROM_WORD1 >> 16) ^ 0x8000) - 0x8000

        li gp, 1
        j done
fail:   slli gp, gp, 1
        ori gp, gp, 1
done:   la t0, tohost
        sw gp, 0(t0)
1:      j 1b

        .balign 4
handler:
        csrr s0, mcause
        csrr s1, mtval
        csrr t5, mepc
        addi t5, t5, 4
        csrw mepc, t5
        mret

        .data
        .zero 64                                # written by checks 10-15
        .balign 8
tohost: .dword 0
