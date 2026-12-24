/* CoreMark port: seeds, timing from mcycle and a final summary. Based on EEMBC's
 * "simple" port (Apache License 2.0). */
#include "coremark.h"
#include "runtime.h"

#if VALIDATION_RUN
#define SEEDS 0x3415, 0x3415, 0x66
#elif PROFILE_RUN
#define SEEDS 0x8, 0x8, 0x8
#else
#define SEEDS 0x0, 0x0, 0x66
#endif
#define FIRST(a, b, c)  a
#define SECOND(a, b, c) b
#define THIRD(a, b, c)  c
#define PICK(which, ...) which(__VA_ARGS__)

volatile ee_s32 seed1_volatile = PICK(FIRST, SEEDS);
volatile ee_s32 seed2_volatile = PICK(SECOND, SEEDS);
volatile ee_s32 seed3_volatile = PICK(THIRD, SEEDS);
volatile ee_s32 seed4_volatile = ITERATIONS;
volatile ee_s32 seed5_volatile = 0;

#if ITERATIONS <= 0
#error "ITERATIONS must be set: automatic calibration needs seconds of simulated time"
#endif

ee_u32 default_num_contexts = 1;

static uint64_t start_cycles, stop_cycles;

void start_time(void) {
  sim_mark = 1;
  start_cycles = read_cycles();
}

void stop_time(void) {
  stop_cycles = read_cycles();
  sim_mark = 2;
}

CORE_TICKS get_time(void) { return stop_cycles - start_cycles; }

secs_ret time_in_secs(CORE_TICKS ticks) { return (secs_ret)ticks / CPU_HZ; }

void portable_init(core_portable *p, int *argc, char *argv[]) {
  (void)argc;
  (void)argv;
  p->portable_id = 1;
}

/* main() returns 0 even if a CRC is wrong, so report the outcome from here. */
void portable_fini(core_portable *p) {
  const core_results *r = (const core_results *)((char *)p - offsetof(core_results, port));
  const CORE_TICKS ticks = get_time();

  p->portable_id = 0;
  ee_printf("---\n");
  ee_printf("CRC check        : %s\n", r->err ? "FAILED" : "passed");
  if (!HAS_CYCLE_COUNTER) {
    ee_printf("NOT A SCORE: built without a cycle counter, functional check only\n");
  } else {
    ee_printf("CoreMark/MHz     : %.4f (%lu cycles, %d Hz clock)\n",
              1e6 * r->iterations / (double)ticks, (unsigned long)ticks, CPU_HZ);
    if (time_in_secs(ticks) < 10)
      ee_printf("NOT A VALID COREMARK SCORE: ran for %.4f s, at least 10 s required\n",
                time_in_secs(ticks));
  }
  if (r->err) _exit(1);
}
