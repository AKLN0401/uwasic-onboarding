# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotb.triggers import ClockCycles
from cocotb.types import Logic
from cocotb.types import LogicArray

async def await_half_sclk(dut):
    """Wait for the SCLK signal to go high or low."""
    start_time = cocotb.utils.get_sim_time(units="ns")
    while True:
        await ClockCycles(dut.clk, 1)
        # Wait for half of the SCLK period (10 us)
        if (start_time + 100*100*0.5) < cocotb.utils.get_sim_time(units="ns"):
            break
    return

def ui_in_logicarray(ncs, bit, sclk):
    """Setup the ui_in value as a LogicArray."""
    return LogicArray(f"00000{ncs}{bit}{sclk}")

async def send_spi_transaction(dut, r_w, address, data):
    """
    Send an SPI transaction with format:
    - 1 bit for Read/Write
    - 7 bits for address
    - 8 bits for data
    
    Parameters:
    - r_w: boolean, True for write, False for read
    - address: int, 7-bit address (0-127)
    - data: LogicArray or int, 8-bit data
    """
    # Convert data to int if it's a LogicArray
    if isinstance(data, LogicArray):
        data_int = int(data)
    else:
        data_int = data
    # Validate inputs
    if address < 0 or address > 127:
        raise ValueError("Address must be 7-bit (0-127)")
    if data_int < 0 or data_int > 255:
        raise ValueError("Data must be 8-bit (0-255)")
    # Combine RW and address into first byte
    first_byte = (int(r_w) << 7) | address
    # Start transaction - pull CS low
    sclk = 0
    ncs = 0
    bit = 0
    # Set initial state with CS low
    dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
    await ClockCycles(dut.clk, 1)
    # Send first byte (RW + Address)
    for i in range(8):
        bit = (first_byte >> (7-i)) & 0x1
        # SCLK low, set COPI
        sclk = 0
        dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
        await await_half_sclk(dut)
        # SCLK high, keep COPI
        sclk = 1
        dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
        await await_half_sclk(dut)
    # Send second byte (Data)
    for i in range(8):
        bit = (data_int >> (7-i)) & 0x1
        # SCLK low, set COPI
        sclk = 0
        dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
        await await_half_sclk(dut)
        # SCLK high, keep COPI
        sclk = 1
        dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
        await await_half_sclk(dut)
    # End transaction - return CS high
    sclk = 0
    ncs = 1
    bit = 0
    dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
    await ClockCycles(dut.clk, 600)
    return ui_in_logicarray(ncs, bit, sclk)

@cocotb.test()
async def test_spi(dut):
    dut._log.info("Start SPI test")

    # Set the clock period to 100 ns (10 MHz)
    clock = Clock(dut.clk, 100, units="ns")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset")
    dut.ena.value = 1
    ncs = 1
    bit = 0
    sclk = 0
    dut.ui_in.value = ui_in_logicarray(ncs, bit, sclk)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)

    dut._log.info("Test project behavior")
    dut._log.info("Write transaction, address 0x00, data 0xF0")
    ui_in_val = await send_spi_transaction(dut, 1, 0x00, 0xF0)  # Write transaction
    assert dut.uo_out.value == 0xF0, f"Expected 0xF0, got {dut.uo_out.value}"
    await ClockCycles(dut.clk, 1000) 

    dut._log.info("Write transaction, address 0x01, data 0xCC")
    ui_in_val = await send_spi_transaction(dut, 1, 0x01, 0xCC)  # Write transaction
    assert dut.uio_out.value == 0xCC, f"Expected 0xCC, got {dut.uio_out.value}"
    await ClockCycles(dut.clk, 100)

    dut._log.info("Write transaction, address 0x30 (invalid), data 0xAA")
    ui_in_val = await send_spi_transaction(dut, 1, 0x30, 0xAA)
    await ClockCycles(dut.clk, 100)

    dut._log.info("Read transaction (invalid), address 0x00, data 0xBE")
    ui_in_val = await send_spi_transaction(dut, 0, 0x30, 0xBE)
    assert dut.uo_out.value == 0xF0, f"Expected 0xF0, got {dut.uo_out.value}"
    await ClockCycles(dut.clk, 100)
    
    dut._log.info("Read transaction (invalid), address 0x41 (invalid), data 0xEF")
    ui_in_val = await send_spi_transaction(dut, 0, 0x41, 0xEF)
    await ClockCycles(dut.clk, 100)

    dut._log.info("Write transaction, address 0x02, data 0xFF")
    ui_in_val = await send_spi_transaction(dut, 1, 0x02, 0xFF)  # Write transaction
    await ClockCycles(dut.clk, 100)

    dut._log.info("Write transaction, address 0x04, data 0xCF")
    ui_in_val = await send_spi_transaction(dut, 1, 0x04, 0xCF)  # Write transaction
    await ClockCycles(dut.clk, 30000)

    dut._log.info("Write transaction, address 0x04, data 0xFF")
    ui_in_val = await send_spi_transaction(dut, 1, 0x04, 0xFF)  # Write transaction
    await ClockCycles(dut.clk, 30000)

    dut._log.info("Write transaction, address 0x04, data 0x00")
    ui_in_val = await send_spi_transaction(dut, 1, 0x04, 0x00)  # Write transaction
    await ClockCycles(dut.clk, 30000)

    dut._log.info("Write transaction, address 0x04, data 0x01")
    ui_in_val = await send_spi_transaction(dut, 1, 0x04, 0x01)  # Write transaction
    await ClockCycles(dut.clk, 30000)

    dut._log.info("SPI test completed successfully")

async def reset_dut(dut):
    clock = Clock(dut.clk, 100, units="ns")
    cocotb.start_soon(clock.start())
    dut.ena.value = 1
    dut.ui_in.value = ui_in_logicarray(1, 0, 0)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)

async def setup_pwm(dut, duty):
    """Enable PWM on uo_out[0] with the given duty cycle register value."""
    await reset_dut(dut)
    await send_spi_transaction(dut, 1, 0x00, 0x01)
    await send_spi_transaction(dut, 1, 0x02, 0x01)
    await send_spi_transaction(dut, 1, 0x04, duty)

def out_bit(dut, bit):
    """Bit of the 16-bit output {uio_out, uo_out}."""
    return (((int(dut.uio_out.value) << 8) | int(dut.uo_out.value)) >> bit) & 1

async def wait_for_level(dut, level, timeout_ns, bit=0):
    """Return the time (ns) the output bit reaches level, or None on timeout."""
    start = cocotb.utils.get_sim_time(units="ns")
    while out_bit(dut, bit) != level:
        await RisingEdge(dut.clk)
        if cocotb.utils.get_sim_time(units="ns") - start > timeout_ns:
            return None
    return cocotb.utils.get_sim_time(units="ns")

async def wait_for_edge(dut, rising, timeout_ns, bit=0):
    t = await wait_for_level(dut, 0 if rising else 1, timeout_ns, bit)
    if t is None:
        return None
    return await wait_for_level(dut, 1 if rising else 0, timeout_ns, bit)

# Long enough to cover several 3 kHz periods (333 us each)
EDGE_TIMEOUT_NS = 1_000_000

async def measure_duty(dut, bit=0):
    """Duty cycle in percent over one period; 0 or 100 if the output never toggles."""
    t_rise = await wait_for_edge(dut, True, EDGE_TIMEOUT_NS, bit)
    if t_rise is None:
        return 100.0 * out_bit(dut, bit)
    t_fall = await wait_for_edge(dut, False, EDGE_TIMEOUT_NS, bit)
    t_next = await wait_for_edge(dut, True, EDGE_TIMEOUT_NS, bit)
    assert None not in (t_fall, t_next), "Output stopped toggling mid-period"
    return 100 * (t_fall - t_rise) / (t_next - t_rise)

@cocotb.test()
async def test_pwm_freq(dut):
    await setup_pwm(dut, 0x80)

    t1 = await wait_for_edge(dut, True, EDGE_TIMEOUT_NS)
    t2 = await wait_for_edge(dut, True, EDGE_TIMEOUT_NS)
    assert t1 is not None and t2 is not None, "PWM output never toggled"

    freq = 1e9 / (t2 - t1)
    dut._log.info(f"PWM frequency: {freq:.1f} Hz")
    assert 2970 <= freq <= 3030, f"Expected 3000 Hz +/- 1%, got {freq:.1f} Hz"
    dut._log.info("PWM Frequency test completed successfully")


@cocotb.test()
async def test_pwm_duty(dut):
    await setup_pwm(dut, 0x00)
    for value in [0x00, 0x01] + list(range(0x10, 0x100, 0x10)) + [0xFE, 0xFF]:
        await send_spi_transaction(dut, 1, 0x04, value)
        expected = 100.0 if value == 0xFF else 100 * value / 256
        duty = await measure_duty(dut)
        dut._log.info(f"Duty 0x{value:02X}: expected {expected:.2f}%, got {duty:.2f}%")
        assert abs(duty - expected) <= 1, f"Duty 0x{value:02X}: expected {expected:.2f}% +/- 1%, got {duty:.2f}%"
    dut._log.info("PWM Duty Cycle test completed successfully")


@cocotb.test()
async def test_pwm_enable_interaction(dut):
    await reset_dut(dut)
    await send_spi_transaction(dut, 1, 0x04, 0x80)
    # (output enable, PWM enable) -> expected duty: output enable takes precedence
    cases = [(0, 0, 0.0), (0, 1, 0.0), (1, 0, 100.0), (1, 1, 50.0)]
    for out_en, pwm_en, expected in cases:
        await send_spi_transaction(dut, 1, 0x00, out_en)
        await send_spi_transaction(dut, 1, 0x01, out_en)
        await send_spi_transaction(dut, 1, 0x02, pwm_en)
        await send_spi_transaction(dut, 1, 0x03, pwm_en)
        for bit in (0, 8):
            duty = await measure_duty(dut, bit)
            assert abs(duty - expected) <= 1, f"out_en={out_en} pwm_en={pwm_en} bit {bit}: expected {expected}%, got {duty:.2f}%"
    dut._log.info("PWM enable interaction test completed successfully")
