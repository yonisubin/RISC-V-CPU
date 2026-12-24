// Checks the C runtime: .data and .rodata copied, .bss cleared, stack, printf.
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "runtime.h"

static const char message[] = "hello world";
static int initialised[4] = {1, -2, 3, 0x12345678};
static int cleared[256];

#define CHECK(n, cond) \
  if (!(cond)) return n

int main(void) {
  char line[64];
  CHECK(1, initialised[0] == 1 && initialised[1] == -2 && initialised[3] == 0x12345678);
  for (unsigned i = 0; i < 256; i++) CHECK(2, cleared[i] == 0);
  CHECK(3, errno == 0);
  CHECK(4, ((uintptr_t)line >> 16) == 0x1000 && ((uintptr_t)line & 3) == 0);
  snprintf(line, sizeof line, "%s %d %05x %.3f", message, initialised[1], 0xabcu, 1.5);
  CHECK(5, strcmp(line, "hello world -2 00abc 1.500") == 0);
#if HAS_CYCLE_COUNTER
  uint64_t t = read_cycles();
  CHECK(6, read_cycles() > t);
#endif
  puts(line);
  return 0;
}
