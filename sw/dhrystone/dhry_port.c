// Runs the unmodified Dhrystone sources from riscv-tests with our timer and run
// count, checks the result and reports DMIPS/MHz.
//
// dhrystone.h fixes the run count and timer, so they are redefined between it
// and the benchmark's main file, which is included here.
#include "dhrystone.h"
#include "runtime.h"

#undef NUMBER_OF_RUNS
#define NUMBER_OF_RUNS DHRY_RUNS
#undef HZ
#define HZ CPU_HZ
#undef CLOCK_TYPE
#undef Start_Timer
#undef Stop_Timer
#if HAS_CYCLE_COUNTER
static uint64_t start_cycles, stop_cycles;
#define CLOCK_TYPE "mcycle"
#define Start_Timer() (sim_mark = 1, start_cycles = read_cycles())
#define Stop_Timer() \
  (stop_cycles = read_cycles(), sim_mark = 2, Begin_Time = 0, End_Time = Too_Small_Time)
#else
#define CLOCK_TYPE "no timer"
#define Start_Timer() (sim_mark = 1)
#define Stop_Timer()  (sim_mark = 2, Begin_Time = 0, End_Time = Too_Small_Time)
#endif

// Upstream's closing figures use 32-bit arithmetic that overflows at 50 MHz, so
// they are dropped and computed below instead.
static int discard(const char *format, ...) {
  (void)format;
  return 0;
}

#define main         dhrystone_main
#define printf       discard
#define debug_printf bench_printf
#include "dhrystone_main.c"
#undef main
#undef printf

#include <stdarg.h>
void bench_printf(const char *format, ...) {
  va_list args;
  va_start(args, format);
  vprintf(format, args);
  va_end(args);
}

static int check(void) {
  return Int_Glob == 5 && Bool_Glob == 1 && Ch_1_Glob == 'A' && Ch_2_Glob == 'B' &&
         Arr_1_Glob[8] == 7 && Arr_2_Glob[8][7] == DHRY_RUNS + 10;
}

static void report(void) {
#if HAS_CYCLE_COUNTER
  const double cycles = (double)(stop_cycles - start_cycles);
  const double seconds = cycles / CPU_HZ;
  printf("Cycles per run   : %.2f (%d runs)\n", cycles / DHRY_RUNS, DHRY_RUNS);
  // 1757 Dhrystones/s is the VAX 11/780, which defines 1 DMIPS.
  printf("DMIPS/MHz        : %.4f\n", 1e6 * DHRY_RUNS / cycles / 1757);
  if (seconds < 2)
    printf("SHORT RUN: %.4f s at %d Hz, Dhrystone asks for at least 2 s\n", seconds, CPU_HZ);
#else
  printf("NOT A SCORE: built without a cycle counter, functional check only\n");
#endif
}

int main(void) {
  dhrystone_main(0, 0);
  const int ok = check();
  printf("---\nGlobals check    : %s\n", ok ? "passed" : "FAILED");
  report();
  return !ok;
}
