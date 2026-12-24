// UART register map. The only place in sw/ that knows it: change it here to
// match the RTL.
#pragma once
#include <stdint.h>

#define UART_BASE   0x20000000u
#define UART_REG(o) (*(volatile uint32_t *)(UART_BASE + (o)))

#define UART_TXDATA UART_REG(0x0)  // write: send bits 7:0
#define UART_RXDATA UART_REG(0x4)
#define UART_STATUS UART_REG(0x8)
#define UART_DIV    UART_REG(0xC)  // clock cycles per bit

#define UART_TX_READY (1u << 0)  // TXDATA can take a byte
#define UART_TX_IDLE  (1u << 1)  // nothing left to send

#define UART_DIV_VALUE(clock_hz, baud) (((clock_hz) + (baud) / 2) / (baud))
