import random

import cocotb
from common import M32, settle, signed


@cocotb.test()
async def every_size_and_offset(dut):
    rng = random.Random(7)
    for funct3 in (0, 1, 2, 4, 5):
        n = 1 << (funct3 & 3)
        for offset in range(0, 4, n):
            for _ in range(200):
                word = rng.getrandbits(32)
                dut.funct3_i.value = funct3
                dut.offset_i.value = offset
                dut.data_i.value = word
                await settle()
                want = word >> 8 * offset & ((1 << 8 * n) - 1)
                if not funct3 & 4:
                    want = signed(want, 8 * n) & M32
                assert int(dut.data_o.value) == want, (funct3, offset, hex(word))
