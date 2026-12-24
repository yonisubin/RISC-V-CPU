/* CoreMark port for the RV32IM core. The benchmark itself is fetched unmodified
 * from EEMBC; see sw/sw.mk. Based on EEMBC's "simple" port (Apache License 2.0). */
#ifndef CORE_PORTME_H
#define CORE_PORTME_H

#include <stddef.h>
#include <stdint.h>

#define HAS_FLOAT  1 /* software floating point, only used for the report */
#define HAS_TIME_H 0
#define USE_CLOCK  0
#define HAS_STDIO  1
#define HAS_PRINTF 1

typedef int16_t  ee_s16;
typedef uint16_t ee_u16;
typedef int32_t  ee_s32;
typedef float    ee_f32;
typedef uint8_t  ee_u8;
typedef uint32_t ee_u32;
typedef uint32_t ee_ptr_int;
typedef size_t   ee_size_t;

/* 64 bits: at 50 MHz a 32-bit count wraps after 85 s. */
typedef uint64_t CORE_TICKS;

#define COMPILER_VERSION "GCC" __VERSION__
#ifndef COMPILER_FLAGS
#error "COMPILER_FLAGS must be a string with the flags used"
#endif
#define MEM_LOCATION "STACK"

#define align_mem(x) (void *)(4 + (((ee_ptr_int)(x) - 1) & ~3))

#define SEED_METHOD SEED_VOLATILE
#define MEM_METHOD  MEM_STACK

#define MULTITHREAD 1
#define USE_PTHREAD 0
#define USE_FORK    0
#define USE_SOCKET  0

#define MAIN_HAS_NOARGC   1
#define MAIN_HAS_NORETURN 0

extern ee_u32 default_num_contexts;

typedef struct CORE_PORTABLE_S {
  ee_u8 portable_id;
} core_portable;

void portable_init(core_portable *p, int *argc, char *argv[]);
void portable_fini(core_portable *p);

#if !defined(PROFILE_RUN) && !defined(PERFORMANCE_RUN) && !defined(VALIDATION_RUN)
#define PERFORMANCE_RUN 1
#endif

#endif
