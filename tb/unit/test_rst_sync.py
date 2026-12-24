import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from common import settle


@cocotb.test()
async def asserts_at_once_and_releases_after_two_edges(dut):
    dut.clk_i.value = 0
    dut.rst_ni.value = 1
    await settle()
    dut.rst_ni.value = 0
    await settle()
    assert dut.rst_no.value == 0  # without a clock

    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    for _ in range(3):
        await FallingEdge(dut.clk_i)
        dut.rst_ni.value = 1
        await FallingEdge(dut.clk_i)
        assert dut.rst_no.value == 0
        await FallingEdge(dut.clk_i)
        assert dut.rst_no.value == 1
        dut.rst_ni.value = 0
        await settle()
        assert dut.rst_no.value == 0
