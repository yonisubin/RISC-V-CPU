"""Helpers shared by the unit tests."""

import random

from cocotb.triggers import Timer

M32 = 0xFFFFFFFF
CORNERS = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, 0xFFFFFFFF, 0x55555555, 0xAAAAAAAA]


def signed(value, bits=32):
    """Two's complement value of the low `bits` bits."""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def operand_pairs(rng: random.Random, count):
    """All pairs of corner values, then random pairs, some of them equal or close."""
    for a in CORNERS:
        for b in CORNERS:
            yield a, b
    for _ in range(count):
        a = rng.getrandbits(32)
        b = rng.choice([rng.getrandbits(32), a, a ^ (1 << rng.randrange(32)), rng.randrange(64)])
        yield a, b


async def settle():
    await Timer(1, unit="ns")
