// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// meter: a level meter for a signed sample stream.
//
// The specification:
//   y        x minus offset, exact. offset is never negative, x may be
//   level    the size of y, times 1, 2, 4 or 8 for gain 0, 1, 2, 3, limited to 4095
//   clipped  high when level had to be limited
//   peak     the largest level of a valid sample since reset, one clock later
//   new_peak high for the clock in which peak has just risen
//   count    how many valid samples since reset
//
// This version compiles on both simulators, and it works for the first sample you try.
// `make lint` has several things to say about it. Decide for each warning whether it is a bug or
// only untidy. Then fix what needs fixing, and run `make test`.

module meter (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [11:0] x,
    input  logic        [10:0] offset,
    input  logic        [1:0]  gain,
    output logic        [11:0] level,
    output logic               clipped,
    output logic        [11:0] peak,
    output logic               new_peak,
    output logic        [15:0] count
);

  logic [12:0] y;
  logic [11:0] size;
  logic [11:0] scaled;
  logic        seen_any;  // for a logic analyzer later on

  assign y    = x - offset;
  assign size = (y < 0) ? 12'(-y) : 12'(y);

  always_comb begin
    case (gain)
      2'd0: scaled = size;
      2'd1: scaled = {size, 1'b0};
      2'd2: scaled = {size, 2'b00};
    endcase
  end

  assign clipped = scaled > 4095;
  assign level   = clipped ? 12'd4095 : scaled;

  always_ff @(posedge clk) begin
    if (rst) peak = '0;
    else if (in_valid && level > peak) peak = level;
  end

  always_ff @(posedge clk) new_peak <= !rst && in_valid && (level > peak);

  always_ff @(posedge clk) begin
    if (rst) count <= '0;
    else count <= count + in_valid;
  end

  always_ff @(posedge clk) begin
    if (rst) seen_any <= 1'b0;
    else if (in_valid) seen_any <= 1'b1;
  end

endmodule
