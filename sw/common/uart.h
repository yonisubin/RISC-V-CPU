// UART register map; the bits are described in rtl/soc/uart.sv. The only place
// in the C code that knows it.
#pragma once
#include <stdint.h>

#define UART_BASE   0x20000000u
#define UART_REG(o) (*(volatile uint32_t *)(UART_BASE + (o)))

#define UART_TXDATA UART_REG(0x0)  // write: send bits 7:0
#define UART_RXDATA UART_REG(0x0)  // read: take the oldest received byte
#define UART_STATUS UART_REG(0x4)
#define UART_DIV    UART_REG(0x8)  // clock cycles per bit, at least 8
#define UART_CTRL   UART_REG(0xC)

#define UART_RX_VALID  (1u << 0)  // STATUS: RXDATA holds a byte
#define UART_TX_READY  (1u << 1)  // STATUS: TXDATA can take a byte
#define UART_TX_IDLE   UART_TX_READY  // there is no transmit buffer
#define UART_OVERRUN   (1u << 2)  // STATUS: received byte lost; write 1 to clear
#define UART_FRAME_ERR (1u << 3)  // STATUS: bad stop bit; write 1 to clear
#define UART_RX_IRQ_EN (1u << 0)  // CTRL: interrupt while RX_VALID

#define UART_DIV_VALUE(clock_hz, baud) (((clock_hz) + (baud) / 2) / (baud))
