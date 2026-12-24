# Directed interrupt tests using the real CLINT. A failing check reports its
# number through tohost. Random interrupts are covered by the lockstep runs.
#
# The handlers set s0 to mcause, s1 to mepc and count in s2, then switch off the
# source in mie, so an interrupt is taken once.
        .option norelax
        .globl _start, tohost
        .equ CLINT, 0x02000000
        .equ MTIMECMP, 0x4000
        .equ SOFT, 1 << 31 | 3
        .equ TIMER, 1 << 31 | 7

        .macro check num, reg, value
        li gp, \num
        li t6, \value
        bne \reg, t6, fail
        .endm
        .macro check_at num, reg, label
        li gp, \num
        la t6, \label
        bne \reg, t6, fail
        .endm

        .section .text.init
_start: li s3, CLINT
        li s4, CLINT + MTIMECMP
        li s2, 0
        la t0, direct
        csrw mtvec, t0

# 1-4: a pending software interrupt waits for MIE, then hits the instruction
# two after the CSR write at the latest.
        li t0, 1
        sw t0, 0(s3)
        lw t0, 0(s3)
        csrwi mie, 8
        nop
        check 1, s2, 0
        csrr t0, mip
        li t1, 0x888
        and t0, t0, t1
        check 2, t0, 8
        csrsi mstatus, 8
        nop
        nop
        check 3, s2, 1
        check 4, s0, SOFT

# 5: mret restored MIE
        csrr t0, mstatus
        andi t0, t0, 0x88
        check 5, t0, 0x88

# 6: no interrupt after the instruction that clears MIE, tried at every distance
# from the store that raises the interrupt.
        .macro critical n
        sw x0, 0(s3)
        lw x0, 0(s3)
        csrsi mstatus, 8
        csrwi mie, 8
        li s1, 0
        li t0, 1
        sw t0, 0(s3)
        .rept \n
        nop
        .endr
last\@: csrci mstatus, 8
        nop
        nop
        nop
        li gp, 6
        la t1, last\@
        bgtu s1, t1, fail       # taken after interrupts were off
        .endm
        critical 0
        critical 1
        critical 2
        critical 3
        critical 4

# 7-9: WFI waits for the timer, then the interrupt returns to the next instruction
        sw x0, 0(s3)
        li s2, 0
        csrsi mstatus, 8
        call timer_soon
        li t0, 0x80
        csrw mie, t0
        wfi
after:  check 7, s2, 1
        check 8, s0, TIMER
        check_at 9, s1, after

# 10-11: with MIE clear, WFI still wakes but no trap is taken
        csrci mstatus, 8
        li s2, 0
        call timer_soon
        li t0, 0x80
        csrw mie, t0
        wfi
        lw s8, 0x7f8(s7)
        check 10, s2, 0
        li gp, 11
        bltu s8, s9, fail       # woke before mtimecmp

# 12-13: vectored mode; software outranks the timer, which is pending as well
        la t0, vectors + 1
        csrw mtvec, t0
        li s2, 0
        li t0, 1
        sw t0, 0(s3)
        lw t0, 0(s3)
        li t0, 0x88
        csrw mie, t0
        csrsi mstatus, 8
        nop
        nop
        check 12, s2, 11        # software (1), then timer (10)
        check 13, s0, TIMER

# 14-15: an exception still goes to the base address in vectored mode
        ecall
skip:   check 14, s0, 11
        check_at 15, s1, skip - 4

        li gp, 1
        j report
fail:   slli gp, gp, 1
        ori gp, gp, 1
report: la t0, tohost
        sw gp, 0(t0)
        j .

# Sets mtimecmp about 40 ticks ahead; s9 holds the new value.
timer_soon:
        li s7, CLINT + 0xb800
        li t0, -1
        sw t0, 0(s4)
        sw x0, 4(s4)
        lw s9, 0x7f8(s7)
        addi s9, s9, 40
        sw s9, 0(s4)
        ret

        .balign 4
direct: csrr s0, mcause
        csrr s1, mepc
        addi s2, s2, 1
        csrw mie, x0
        mret

        .balign 64
vectors:
        j exception
        .rept 2
        j fail
        .endr
        j soft
        .rept 3
        j fail
        .endr
        j timer
exception:
        csrr s0, mcause
        csrr s1, mepc
        addi t0, s1, 4
        csrw mepc, t0
        mret
soft:   li t0, 8
        addi s2, s2, 1
        csrc mie, t0
        mret
timer:  csrr s0, mcause
        li t0, 0x80
        addi s2, s2, 10
        csrc mie, t0
        mret

        .data
        .balign 8
tohost: .dword 0
