## How it works

An SPI peripheral (mode 0, write-only) sets five 8-bit registers that control a 3 kHz PWM peripheral driving all 16 outputs.

Each SPI frame is 16 bits, MSB first: 1 R/W bit (1 = write), a 7-bit address, and 8 bits of data. The inputs are synchronized to `clk` with two flip-flops, and a register is written only when nCS rises after exactly 16 bits. Read frames and addresses above 0x04 are ignored.

| Address | Register | Reset |
|---|---|---|
| 0x00 | Output enable, uo_out[7:0] | 0x00 |
| 0x01 | Output enable, uio_out[7:0] | 0x00 |
| 0x02 | PWM mode enable, uo_out[7:0] | 0x00 |
| 0x03 | PWM mode enable, uio_out[7:0] | 0x00 |
| 0x04 | PWM duty cycle (0x00 = 0%, 0xFF = 100%) | 0x00 |

An output is low when its enable bit is 0. With the enable bit set it is high, or follows the PWM signal if its PWM mode bit is also set.

## How to test

Run a 10 MHz clock and drive SCLK, COPI, and nCS from an SPI controller in mode 0. For example, write 0x01 to 0x00, 0x01 to 0x02, and 0x80 to 0x04 to get a 50% duty 3 kHz signal on uo_out[0].

## External hardware

An SPI controller (e.g. a microcontroller) and a logic analyzer or LEDs on the outputs.
