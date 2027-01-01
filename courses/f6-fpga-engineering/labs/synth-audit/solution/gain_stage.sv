// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// gain_stage: multiply by 1, 2, 4 or 8, clip to 16 bits, and count the clipped samples.
// RFSoC University, F6 module 7.
// Reference answer: every case covered, and a counter as wide as its output.
module gain_stage (
    input  logic               clk,
    input  logic               rst,        // synchronous, active high
    input  logic               valid,
    input  logic        [ 1:0] gain,       // 0, 1, 2, 3 means times 1, 2, 4, 8
    input  logic signed [15:0] x,
    output logic signed [15:0] y,
    output logic               y_valid,
    output logic        [23:0] sat_count
);

  logic signed [15:0] x_q;
  logic        [ 1:0] gain_q;
  logic               valid_q;
  logic signed [18:0] wide;
  logic signed [15:0] y_next;
  logic               clipped;
  logic        [23:0] events;

  // The gain is a shift. Nineteen bits hold the largest result.
  always_comb begin
    case (gain_q)
      2'd0: wide = 19'(x_q);
      2'd1: wide = 19'(x_q) <<< 1;
      2'd2: wide = 19'(x_q) <<< 2;
      default: wide = 19'(x_q) <<< 3;
    endcase
  end

  // Clip to what sixteen bits can hold.
  assign y_next  = (wide > 19'sd32767) ? 16'sd32767 : (wide < -19'sd32768) ? -16'sd32768 : wide[15:0];
  assign clipped = (wide > 19'sd32767) || (wide < -19'sd32768);

  always_ff @(posedge clk) begin
    x_q     <= x;
    gain_q  <= gain;
    valid_q <= valid;
    y       <= y_next;
    y_valid <= valid_q;
    if (valid_q && clipped) events <= events + 1'b1;
    if (rst) begin
      valid_q <= 1'b0;
      y_valid <= 1'b0;
      events  <= '0;
    end
  end

  assign sat_count = 24'(events);

endmodule
