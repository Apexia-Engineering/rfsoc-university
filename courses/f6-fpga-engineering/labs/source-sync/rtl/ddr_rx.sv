// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ddr_rx: one DDR data line and its clock in, aligned bytes out.
// RFSoC University, F6 module 12. Given; bit_align inside it is your job.

module ddr_rx #(
    parameter int WINDOW_PS = 0
) (
    input  logic       rx_clk,
    input  logic       rx_d,
    input  logic       train,    // the far end is sending the training byte
    output logic [1:0] pair,     // the two bits of each clock, first one in bit 0
    output logic       valid,    // word is new
    output logic [7:0] word,     // first bit received in bit 0
    output logic       aligned
);

  logic [7:0] shift;
  logic [1:0] count;
  logic       raw_valid;

  initial begin
    shift     = '0;
    count     = '0;
    raw_valid = 1'b0;
  end

  iddr_model #(.WINDOW_PS(WINDOW_PS)) iddr (.c(rx_clk), .d(rx_d), .q1(pair[0]), .q2(pair[1]));

  always_ff @(posedge rx_clk) begin
    shift     <= {pair, shift[7:2]};
    count     <= count + 1'b1;
    raw_valid <= (count == 2'd3);
  end

  bit_align align (.clk(rx_clk), .train(train), .in_valid(raw_valid), .in_word(shift),
                   .out_valid(valid), .out_word(word), .aligned(aligned));

endmodule
