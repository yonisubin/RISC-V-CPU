import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer


@cocotb.test()
async def counts_holds_wraps_and_resets(dut):
    dut.rst_ni.value = 0
    dut.en_i.value = 0
    cocotb.start_soon(Clock(dut.clk_i, 20, unit="ns").start())
    await FallingEdge(dut.clk_i)
    assert dut.count_o.value == 0

    dut.rst_ni.value = 1
    dut.en_i.value = 1
    top = 1 << len(dut.count_o)
    for i in range(1, top + 3):
        await FallingEdge(dut.clk_i)
        assert dut.count_o.value == i % top

    dut.en_i.value = 0
    await FallingEdge(dut.clk_i)
    assert dut.count_o.value == 2

    dut.rst_ni.value = 0  # asynchronous: takes effect without a clock edge
    await Timer(1, unit="ns")
    assert dut.count_o.value == 0
