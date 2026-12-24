import random

import cocotb
from common import settle


@cocotb.test()
async def every_size_and_offset(dut):
    rng = random.Random(6)
    for size in (0, 1, 2):
        n = 1 << size
        for offset in range(4):
            for _ in range(200):
                data = rng.getrandbits(32)
                dut.size_i.value = size
                dut.offset_i.value = offset
                dut.data_i.value = data
                await settle()
                aligned = offset % n == 0
                assert bool(dut.misaligned_o.value) == (not aligned)
                if not aligned:
                    continue
                assert int(dut.be_o.value) == ((1 << n) - 1) << offset
                for i in range(n):  # each enabled lane carries the right byte
                    lane = int(dut.data_o.value) >> 8 * (offset + i) & 0xFF
                    assert lane == data >> 8 * i & 0xFF
