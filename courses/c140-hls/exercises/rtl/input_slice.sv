// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The register at an AXI4-Stream input, two words deep, with a source that is always valid and
// never looks at ready. Words that find both places taken are lost.
`default_nettype none
module input_slice (
  input  wire logic       clk,
  input  wire logic       rst,
  input  wire logic [3:0] sample,     // a new one on every clock, TVALID is always 1
  input  wire logic       read,       // the kernel takes a word: TREADY behind the register
  output logic      [3:0] data        // what the kernel sees
);
  logic       valid, spare_valid;
  logic [3:0] spare;

  always_ff @(posedge clk) begin
    if (!valid || read) begin
      valid       <= 1'b1;
      data        <= spare_valid ? spare : sample;
      spare_valid <= 1'b0;
    end else if (!spare_valid) begin
      spare       <= sample;
      spare_valid <= 1'b1;
    end
    if (rst) begin
      valid       <= 1'b0;
      spare_valid <= 1'b0;
    end
  end
endmodule
`default_nettype wire
