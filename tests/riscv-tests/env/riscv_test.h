// Reduced environment for riscv-tests: no CSRs, no traps, no privilege modes.
// The stock environment needs all three, which arrive in M4; until then a trap
// ends the simulation as a failure, so nothing is hidden by leaving them out.
#ifndef RISCV_TEST_H
#define RISCV_TEST_H

#define RVTEST_RV32U
#define TESTNUM gp

#define RVTEST_CODE_BEGIN                                                      \
        .section .text.init;                                                   \
        .globl _start;                                                         \
_start: li TESTNUM, 0;

#define RVTEST_CODE_END                                                        \
        .word 0 /* illegal: running off the end must not look like a pass */

#define RVTEST_REPORT                                                          \
        la t5, tohost;                                                         \
        sw TESTNUM, 0(t5);                                                     \
1:      j 1b;

#define RVTEST_PASS                                                            \
        li TESTNUM, 1;                                                         \
        RVTEST_REPORT

#define RVTEST_FAIL                                                            \
        slli TESTNUM, TESTNUM, 1;                                              \
        ori TESTNUM, TESTNUM, 1;                                               \
        RVTEST_REPORT

#define RVTEST_DATA_BEGIN                                                      \
        .pushsection .tohost, "aw", @progbits;                                 \
        .balign 4;                                                             \
        .globl tohost;                                                         \
tohost: .word 0;                                                               \
        .popsection;

#define RVTEST_DATA_END

#endif
