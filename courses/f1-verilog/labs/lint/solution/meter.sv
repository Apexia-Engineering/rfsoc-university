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

  logic signed [12:0] y;       // -2048 - 2047 = -4095 to 2047 - 0: 13 bits, signed
  logic        [11:0] size;
  logic        [14:0] scaled;  // 4095 times 8 needs 15 bits

  // Waiver: seen_any is there for a logic analyzer, so nothing in the design reads it.
  // verilator lint_off UNUSEDSIGNAL
  logic seen_any;
  // verilator lint_on UNUSEDSIGNAL

  assign y    = 13'(x) - $signed({2'b00, offset});  // one unsigned operand would make it all unsigned
  assign size = (y < 0) ? 12'(-y) : 12'(y);

  assign scaled = 15'(size) << gain;

  assign clipped = scaled > 15'd4095;
  assign level   = clipped ? 12'd4095 : scaled[11:0];

  always_ff @(posedge clk) begin
    if (rst) peak <= '0;
    else if (in_valid && level > peak) peak <= level;
  end

  always_ff @(posedge clk) new_peak <= !rst && in_valid && (level > peak);

  always_ff @(posedge clk) begin
    if (rst) count <= '0;
    else count <= count + 16'(in_valid);
  end

  always_ff @(posedge clk) begin
    if (rst) seen_any <= 1'b0;
    else if (in_valid) seen_any <= 1'b1;
  end

endmodule
