"""The far end of a serial line, 8N1."""

import cocotb
from cocotb.queue import Queue
from cocotb.triggers import ClockCycles, FallingEdge


async def send(clk, line, data, div, stop=1):
    """Send bytes; `div` is clocks per bit and may be fractional."""
    edge = now = 0.0
    for byte in data:
        for bit in [0, *((byte >> i) & 1 for i in range(8)), stop]:
            line.value = bit
            edge += div
            await ClockCycles(clk, round(edge) - round(now), rising=False)
            now = edge
    line.value = 1


class Receiver:
    """Collects the bytes sent on a line."""

    def __init__(self, clk, line, div):
        self.clk, self.line, self.div = clk, line, div
        self.queue = Queue()
        self.task = cocotb.start_soon(self._run())

    async def _run(self):
        while True:
            await FallingEdge(self.line)
            await ClockCycles(self.clk, self.div // 2, rising=False)
            assert self.line.value == 0, "start bit"
            byte = 0
            for i in range(8):
                await ClockCycles(self.clk, self.div, rising=False)
                byte |= int(self.line.value) << i
            await ClockCycles(self.clk, self.div, rising=False)
            assert self.line.value == 1, "stop bit"
            self.queue.put_nowait(byte)

    async def get(self):
        return await self.queue.get()

    def empty(self):
        return self.queue.empty()

    def stop(self):
        self.task.cancel()
