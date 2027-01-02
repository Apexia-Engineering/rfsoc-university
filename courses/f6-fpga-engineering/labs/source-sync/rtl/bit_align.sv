// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// bit_align: find where each byte starts in a deserialized stream.
// RFSoC University, F6 module 12. Your job: one line, marked below.
//
// While train is high the far end repeats TRAINING. The output is an 8-bit window
// onto the last 16 bits; each time it does not read TRAINING, the window moves one
// bit, and after eight words in a row that do, aligned goes high. The window stays
// where it is once train falls.

module bit_align #(
    parameter logic [7:0] TRAINING = 8'b0010_1100  // all eight rotations differ
) (
    input  logic       clk,
    input  logic       train,
    input  logic       in_valid,
    input  logic [7:0] in_word,    // first bit received in bit 0
    output logic       out_valid,
    output logic [7:0] out_word,
    output logic       aligned
);

  logic [7:0] older;
  logic [2:0] slip;
  logic [2:0] good;
  logic [7:0] window;

  initial begin
    older     = '0;
    slip      = '0;
    good      = '0;
    out_valid = 1'b0;
    out_word  = '0;
    aligned   = 1'b0;
  end

  assign window = 8'({in_word, older} >> slip);

  always_ff @(posedge clk) begin
    out_valid <= in_valid;
    if (in_valid) begin
      older    <= in_word;
      out_word <= window;
      if (train) begin
        if (window != TRAINING) begin
          // move the window one bit
          good    <= '0;
          aligned <= 1'b0;
        end else begin
          if (good != 3'd7) good <= good + 1'b1;
          else aligned <= 1'b1;
        end
      end
    end
  end

endmodule
