// Runtime for bare-metal C programs. printf comes from picolibc.
#pragma once
#include <stdint.h>

#ifndef CPU_HZ
#define CPU_HZ 50000000
#endif

#ifdef __riscv_zicsr
#define HAS_CYCLE_COUNTER 1
#else
#define HAS_CYCLE_COUNTER 0  // RV32I test builds: read_cycles() is always 0
#endif

static inline uint64_t read_cycles(void) {
#if HAS_CYCLE_COUNTER
  uint32_t hi, lo, again;
  do {
    __asm__ volatile("csrr %0, mcycleh; csrr %1, mcycle; csrr %2, mcycleh"
                     : "=r"(hi), "=r"(lo), "=r"(again));
  } while (hi != again);
  return (uint64_t)hi << 32 | lo;
#else
  return 0;
#endif
}

// Marks the timed region for sw/tools/simcon.py: 1 at the start, 2 at the end.
extern volatile uint32_t sim_mark;

void console_flush(void);
void _exit(int code) __attribute__((noreturn));
