# Start-up code for C programs, linked at address 0 with c.ld.
#
# Entered with nothing but the PC defined: registers and data RAM may hold
# anything. Also provides _exit, which reports through `tohost`.

    .section .text.init
    .globl _start
_start:
    .option push
    .option norelax
    la   gp, __global_pointer$
    .option pop
    la   sp, __stack_top
    la   tp, __tls_base
#ifdef __riscv_zicsr
    csrw mie, zero
    la   t0, _trap
    csrw mtvec, t0
#endif

    # .rodata and .data, from instruction RAM to data RAM
    la   t0, __data_load
    la   t1, __data_start
    la   t2, __data_end
    bgeu t1, t2, 2f
1:  lw   t3, 0(t0)
    sw   t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    bltu t1, t2, 1b
2:
    la   t1, __bss_start
    la   t2, __bss_end
    bgeu t1, t2, 2f
1:  sw   zero, 0(t1)
    addi t1, t1, 4
    bltu t1, t2, 1b
2:
    li   a0, 0
    li   a1, 0
    call main
    # fall through with main's return value

# void _exit(int code): 0 is a pass, anything else a failure. The simulator
# stops on the store, as for riscv-tests; the chip stays in the loop.
    .globl _exit
_exit:
    mv   s0, a0
    call console_flush
    slli t0, s0, 1
    ori  t0, t0, 1
    la   t1, tohost
    sw   t0, 0(t1)
1:  j    1b

#ifdef __riscv_zicsr
# Any trap ends the program with code 1000 + mcause. Programs that handle traps
# set mtvec themselves.
    .balign 4
_trap:
    csrr t0, mcause
    slli t0, t0, 1
    li   t1, 2001
    add  t0, t0, t1
    la   t1, tohost
    sw   t0, 0(t1)
1:  j    1b
#endif

    .section .sbss, "aw", @nobits
    .balign 4
    .globl tohost
tohost: .space 4
