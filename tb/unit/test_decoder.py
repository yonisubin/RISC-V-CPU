import random

import cocotb
from common import M32, settle, signed

RS1, PC, ZERO = 0, 1, 2
ALU, MEM, PC4 = 0, 1, 2


def bits(x, hi, lo):
    return (x >> lo) & ((1 << (hi - lo + 1)) - 1)


# Immediates assembled bit by bit from the format diagrams in the ISA manual.
def imm_i(x):
    return signed(bits(x, 31, 20), 12)


def imm_s(x):
    return signed(bits(x, 31, 25) << 5 | bits(x, 11, 7), 12)


def imm_b(x):
    return signed(
        bits(x, 31, 31) << 12 | bits(x, 7, 7) << 11 | bits(x, 30, 25) << 5 | bits(x, 11, 8) << 1, 13
    )


def imm_u(x):
    return x & 0xFFFFF000


def imm_j(x):
    return signed(
        bits(x, 31, 31) << 20 | bits(x, 19, 12) << 12 | bits(x, 20, 20) << 11 | bits(x, 30, 21) << 1,
        21,
    )


FLAGS = "rd_we uses_rs1 uses_rs2 branch jal jalr load store fence_i ecall ebreak"
FLAGS = (FLAGS + " mret wfi csr mul div").split()


def spec(flags, imm=None, **fields):
    return {**{f: f in flags.split() for f in FLAGS}, "imm": imm, **fields}


UPPER = 0x0000007F
F3 = 0x0000707F
F7 = 0xFE00707F
FULL = 0xFFFFFFFF

# (mask, match, expected controls); match values are from the ISA manual.
TABLE = [
    (UPPER, 0x37, spec("rd_we", imm_u, op_a=ZERO, op_b_imm=1, alu_op=0, wb=ALU)),  # lui
    (UPPER, 0x17, spec("rd_we", imm_u, op_a=PC, op_b_imm=1, alu_op=0, wb=ALU)),  # auipc
    (UPPER, 0x6F, spec("rd_we jal", imm_j, wb=PC4)),
    (F3, 0x67, spec("rd_we uses_rs1 jalr", imm_i, op_a=RS1, op_b_imm=1, alu_op=0, wb=PC4)),
    (F3, 0x0F, spec("")),  # fence
    (F3, 0x100F, spec("fence_i")),
    (FULL, 0x73, spec("ecall")),
    (FULL, 0x100073, spec("ebreak")),
    (FULL, 0x30200073, spec("mret")),
    (FULL, 0x10500073, spec("wfi")),
]
for f3 in (0, 1, 4, 5, 6, 7):
    TABLE.append((F3, 0x63 | f3 << 12, spec("uses_rs1 uses_rs2 branch", imm_b)))
for f3 in (0, 1, 2, 4, 5):
    e = spec("rd_we uses_rs1 load", imm_i, op_a=RS1, op_b_imm=1, alu_op=0, wb=MEM)
    TABLE.append((F3, 0x03 | f3 << 12, e))
for f3 in (0, 1, 2):
    e = spec("uses_rs1 uses_rs2 store", imm_s, op_a=RS1, op_b_imm=1, alu_op=0)
    TABLE.append((F3, 0x23 | f3 << 12, e))
for f3 in (0, 2, 3, 4, 6, 7):
    e = spec("rd_we uses_rs1", imm_i, op_a=RS1, op_b_imm=1, alu_op=f3, wb=ALU)
    TABLE.append((F3, 0x13 | f3 << 12, e))
for f3, alt in ((1, 0), (5, 0), (5, 1)):
    e = spec("rd_we uses_rs1", imm_i, op_a=RS1, op_b_imm=1, alu_op=alt << 3 | f3, wb=ALU)
    TABLE.append((F7, 0x13 | f3 << 12 | alt << 30, e))
for f3, alt in [(f, 0) for f in range(8)] + [(0, 1), (5, 1)]:
    e = spec("rd_we uses_rs1 uses_rs2", op_a=RS1, op_b_imm=0, alu_op=alt << 3 | f3, wb=ALU)
    TABLE.append((F7, 0x33 | f3 << 12 | alt << 30, e))
for f3 in (1, 2, 3, 5, 6, 7):
    TABLE.append((F3, 0x73 | f3 << 12, spec("rd_we csr uses_rs1" if f3 < 4 else "rd_we csr")))
for f3 in range(8):
    e = spec("rd_we uses_rs1 uses_rs2 " + ("mul" if f3 < 4 else "div"))
    TABLE.append((F7, 0x33 | f3 << 12 | 1 << 25, e))


async def check(dut, x):
    dut.instr_i.value = x
    await settle()
    hits = [e for mask, match, e in TABLE if x & mask == match]
    assert len(hits) <= 1
    if not hits:
        assert dut.illegal_o.value == 1, f"{x:#010x} should be illegal"
        assert dut.any_o.value == 0, f"{x:#010x} is illegal but has side effects"
        return False
    assert dut.illegal_o.value == 0, f"{x:#010x} should be legal"
    for name, want in hits[0].items():
        if name == "imm":
            if want:
                assert int(dut.imm_o.value) == want(x) & M32, f"{x:#010x} imm"
        else:
            got = int(getattr(dut, f"{name}_o").value)
            assert got == int(want), f"{x:#010x} {name}: got {got}, want {want}"
    return True


@cocotb.test()
async def every_instruction(dut):
    assert len(TABLE) == 57  # 40 RV32I, FENCE.I, MRET, WFI, 6 Zicsr and 8 M
    rng = random.Random(3)
    for mask, match, _ in TABLE:
        for _ in range(300):
            assert await check(dut, match | (rng.getrandbits(32) & ~mask))


@cocotb.test()
async def every_opcode_and_function_code(dut):
    rng = random.Random(4)
    for opcode in range(128):
        for funct3 in range(8):
            for funct7 in range(128):
                rest = rng.getrandbits(32) & 0x01FF8F80
                await check(dut, funct7 << 25 | funct3 << 12 | opcode | rest)


@cocotb.test()
async def near_misses_of_system_instructions(dut):
    for x in (0x73, 0x100073, 0x30200073, 0x10500073):
        for bit in range(32):
            await check(dut, x ^ (1 << bit))
