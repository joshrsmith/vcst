# Tests marked skip=True, which VCST leaves out unless they are named in full, checked by check.py
import cocotb
from cocotb.triggers import Timer

from vcst.utils import set_top_level


@cocotb.test()
async def runs(dut):
    await Timer(1, "ns")


@cocotb.test(skip=True)
async def left_out(dut):
    await Timer(1, "ns")


@cocotb.test(skip=True)
async def also_left_out(dut):
    await Timer(1, "ns")


set_top_level("skip_dut", "entity", "lib")
