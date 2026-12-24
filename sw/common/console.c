// Console output for picolibc's stdio.
//
// CONSOLE_UART: the UART. Otherwise each character is stored to `sim_console`,
// where the simulator side picks it up from the retire trace; this needs no
// peripheral.
#include <stdio.h>

#include "runtime.h"

volatile uint32_t sim_mark;

#ifdef CONSOLE_UART
#include "uart.h"
#ifndef UART_BAUD
#define UART_BAUD 115200
#endif

static void put(char c) {
  static char ready;
  if (!ready) {
    UART_DIV = UART_DIV_VALUE(CPU_HZ, UART_BAUD);
    ready = 1;
  }
  while (!(UART_STATUS & UART_TX_READY)) {}
  UART_TXDATA = (uint8_t)c;
}

void console_flush(void) {
  while (!(UART_STATUS & UART_TX_IDLE)) {}
}
#else
volatile uint32_t sim_console;

static void put(char c) { sim_console = (uint8_t)c; }

void console_flush(void) {}
#endif

static int console_putc(char c, FILE *f) {
  (void)f;
#ifdef CONSOLE_UART
  if (c == '\n') put('\r');
#endif
  put(c);
  return (unsigned char)c;
}

static FILE console = FDEV_SETUP_STREAM(console_putc, NULL, NULL, _FDEV_SETUP_WRITE);
FILE *const stdout = &console;
FILE *const stderr = &console;
