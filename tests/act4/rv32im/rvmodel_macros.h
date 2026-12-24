// How the certification tests talk to our simulator.
#ifndef _RVMODEL_MACROS_H
#define _RVMODEL_MACROS_H

// Set by the configuration: rv32i has no CSRs, so the tests must not touch them.
#ifdef ZICSR_SUPPORTED
#define STANDARD_SM_SUPPORTED
#endif

// The simulator stops at the first nonzero write to `tohost`: 1 is a pass,
// anything else a failure. This is the convention of riscv-tests.
#define RVMODEL_DATA_SECTION                          \
  .pushsection .tohost, "aw", @progbits             ; \
  .balign 8; .global tohost; tohost: .dword 0       ; \
  .balign 8; .global fromhost; fromhost: .dword 0   ; \
  .global sim_console; sim_console: .word 0         ; \
  .popsection

#define RVMODEL_HALT(_CODE) \
  li x1, _CODE            ; \
  la t0, tohost           ; \
1: sw x1, 0(t0)           ; \
  sw x0, 4(t0)            ; \
  j 1b

#define RVMODEL_HALT_PASS RVMODEL_HALT(1)
#define RVMODEL_HALT_FAIL RVMODEL_HALT(3)

// The simulator prints each nonzero word written to `sim_console` as a
// character. Failing tests explain themselves this way.
#define RVMODEL_IO_WRITE_STR(_R1, _R2, _R3, _STR_PTR) \
  la _R2, sim_console       ; \
1: lbu _R1, 0(_STR_PTR)     ; \
  beqz _R1, 2f              ; \
  sw _R1, 0(_R2)            ; \
  addi _STR_PTR, _STR_PTR, 1; \
  j 1b                      ; \
2:

// Unmapped in every memory map we use
#define RVMODEL_ACCESS_FAULT_ADDRESS 0x40000000

// CLINT, with the usual register offsets
#define RVMODEL_MSIP_ADDRESS     0x02000000
#define RVMODEL_MTIMECMP_ADDRESS 0x02004000
#define RVMODEL_MTIME_ADDRESS    0x0200BFF8

#define RVMODEL_SET_MSW_INT(_R1, _R2) \
  li _R1, 1                         ; \
  li _R2, RVMODEL_MSIP_ADDRESS      ; \
  sw _R1, 0(_R2)
#define RVMODEL_CLR_MSW_INT(_R1, _R2) \
  li _R2, RVMODEL_MSIP_ADDRESS      ; \
  sw x0, 0(_R2)

// External interrupt: a test device at 0x3000_0000, simulation only, with the
// register layout of Sail's "simple interrupt generator". A word written to
// offset 4 sets (bit 31 = 1) or clears (bit 31 = 0) the lines selected by the
// other bits; bit 11 is the machine external interrupt.
#define ACT4_IRQ_ADDRESS 0x30000004
#define RVMODEL_SET_MEXT_INT(_R1, _R2) \
  li _R1, 0x80000800                 ; \
  li _R2, ACT4_IRQ_ADDRESS           ; \
  sw _R1, 0(_R2)
#define RVMODEL_CLR_MEXT_INT(_R1, _R2) \
  li _R1, 0x00000800                 ; \
  li _R2, ACT4_IRQ_ADDRESS           ; \
  sw _R1, 0(_R2)

// Loop iterations allowed for an interrupt to arrive
#define RVMODEL_INTERRUPT_LATENCY 100
// mtime ticks from arming a timer interrupt to its arrival
#define RVMODEL_TIMER_INT_SOON_DELAY 1000

#endif
