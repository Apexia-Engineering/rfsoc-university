// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// uart_tx: sends bytes as 8N1 frames. Given.
//
//   - tx idles high. A frame is a 0, the eight data bits with the lowest first, and a 1.
//   - each of the ten bits lasts exactly CLKS_PER_BIT clocks
//   - a byte moves from in_data in a clock where in_valid and in_ready are both high
//   - in_ready rises in the last clock of the stop bit, so frames can follow with no gap

module uart_tx #(
    parameter int CLKS_PER_BIT = 868  // 100 MHz and 115,200 baud
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    output logic       tx
);

  localparam int CW = $clog2(CLKS_PER_BIT);
  localparam logic [CW-1:0] FULL_BIT = CW'(CLKS_PER_BIT - 1);

  logic [CW-1:0] clks;       // clocks left in this bit, minus one
  logic [3:0]    bits_left;  // bits of the frame not finished yet, 0 when idle
  logic [8:0]    shreg;      // the bits after the one on the line, next one at the bottom

  assign in_ready = (bits_left == 4'd0) || (bits_left == 4'd1 && clks == '0);

  always_ff @(posedge clk) begin
    if (rst) begin
      tx        <= 1'b1;
      bits_left <= 4'd0;
    end else if (in_ready) begin
      tx        <= !in_valid;  // the start bit, or idle
      bits_left <= in_valid ? 4'd10 : 4'd0;
      clks      <= FULL_BIT;
      shreg     <= {1'b1, in_data};
    end else if (clks != '0) begin
      clks <= clks - 1'b1;
    end else begin
      tx        <= shreg[0];
      shreg     <= {1'b1, shreg[8:1]};
      bits_left <= bits_left - 1'b1;
      clks      <= FULL_BIT;
    end
  end

endmodule
