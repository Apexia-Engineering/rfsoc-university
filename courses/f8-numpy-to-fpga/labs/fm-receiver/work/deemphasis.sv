// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// deemphasis: a one-pole low-pass that undoes the transmitter's pre-emphasis.
//   s <= s + alpha * (x - s)
// The register s keeps 8 more fractional bits than the audio. Without them the
// small steps round to nothing and the output sticks.
// golden.deemphasis() is the model.
// RFSoC University, F8 module 9.
//
// Your turn. Rounding, the output and the valid bits are done. This version
// passes the audio straight through. Write the three steps of the filter:
//   err  <= the input, moved up by FRAC bits, minus s
//   step <= err times ALPHA (ALPHA is unsigned: give it a sign bit before you multiply)
//   s    <= s plus step, rounded and shifted right by 16, but only when v2 is high
// golden.deemphasis() is the model, and `make test BLOCK=deemph` checks it.
`default_nettype none

module deemphasis #(
  parameter logic [15:0] ALPHA = 16'd15895,   // 1 - exp(-1 / (48000 * 75e-6)), times 2^16
  parameter int          FRAC  = 8
) (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,         // at most one sample every 3 clocks
  input  wire  signed [15:0] s_data,
  output logic               m_valid,
  output logic signed [15:0] m_data
);

  localparam int SW = 16 + FRAC;              // 24 bits of state

  logic signed [SW-1:0]  s;
  logic signed [SW:0]    err;                 // a difference needs one more bit
  logic signed [SW+17:0] step;                // times a 17-bit signed alpha
  logic                  v1, v2, v3;
  // s always lies between its old value and the input, so it needs no clamp.
  wire signed [15:0]     rounded = 16'((s + SW'(1 << (FRAC - 1))) >>> FRAC);

  always_ff @(posedge clk) begin
    if (rst) begin
      s <= '0;
      {v1, v2, v3, m_valid} <= '0;
      err    <= '0;
      step   <= '0;
      m_data <= '0;
    end else begin
      err  <= (SW+1)'(s_data) <<< FRAC;                // TODO
      step <= (SW+18)'(err);                           // TODO
      if (v2) s <= SW'(step);                          // TODO
      m_data <= rounded;
      {m_valid, v3, v2, v1} <= {v3, v2, v1, s_valid};
    end
  end

endmodule

`default_nettype wire
