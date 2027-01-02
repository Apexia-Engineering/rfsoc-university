// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sine_rom: a table in block RAM, loaded from a text file when the FPGA is configured. Given.
// make_sine.py writes the file. addr counts through one period; dout is a signed Q1.15 sample,
// one clock later.

module sine_rom #(
    parameter int    W         = 16,
    parameter int    DEPTH     = 1024,
    parameter string INIT_FILE = "sine.mem",
    localparam int   AW        = $clog2(DEPTH)
) (
    input  logic                clk,
    input  logic [AW-1:0]       addr,
    output logic signed [W-1:0] dout
);

  logic [W-1:0] rom [0:DEPTH-1];

  initial $readmemh(INIT_FILE, rom);

  always_ff @(posedge clk) dout <= rom[addr];

endmodule
