#!/usr/bin/env python3
"""Writes the boot ROM module from the bootloader ELF: mkrom.py boot.elf boot_rom.sv"""

import struct
import sys
from pathlib import Path

from uart_load import segments

BASE, SIZE = 0x0001_0000, 4096

TEMPLATE = """\
// Boot ROM, built from logic cells. Generated from sw/boot/boot.S by
// sw/boot/mkrom.py (make -f sw/boot/boot.mk rom); do not edit.
//
// Same timing as sram_wrap: data follows the clock edge that takes the request
// and holds until the next one. Unused words read as 0, an illegal instruction.
module boot_rom (
    input  logic        clk_i,
    input  logic        rst_ni,
    input  logic        req_i,
    input  logic [ 9:0] addr_i,  // word address
    output logic [31:0] rdata_o
);

  logic [9:0] addr_q;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) addr_q <= '0;
    else if (req_i) addr_q <= addr_i;
  end

  always_comb begin
    unique case (addr_q)
%s
      default: rdata_o = 32'h00000000;
    endcase
  end

endmodule
"""


def render(elf):
    ((addr, data),) = segments(elf)
    if addr != BASE or len(data) > SIZE:
        raise SystemExit(f"{elf}: must be one segment of at most {SIZE} bytes at {BASE:#x}")
    data += bytes(-len(data) % 4)
    lines = [
        f"      10'h{i:03x}: rdata_o = 32'h{word:08x};" for i, (word,) in enumerate(struct.iter_unpack("<I", data))
    ]
    return TEMPLATE % "\n".join(lines)


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(render(sys.argv[1]))
