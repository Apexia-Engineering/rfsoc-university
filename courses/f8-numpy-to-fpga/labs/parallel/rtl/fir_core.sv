// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_core: the arithmetic of the 31-tap filter without its delay line. Give it
// a window of 31 samples and it returns one output 7 clocks later. These are
// steps 2 to 4 of fir_pipe, moved into a block so that several can work side by
// side on different windows.
// RFSoC University, F8 module 6.
`default_nettype none

module fir_core #(
  parameter  int X_BITS = 16,
  parameter  int Y_BITS = 16,
  localparam int N      = fir_coefs_pkg::N_TAPS
) (
  input  wire                      clk,
  // Sample k, counting back in time from 0 = newest, sits at [X_BITS*k +: X_BITS].
  input  wire [N*X_BITS-1:0]       window,
  output logic signed [Y_BITS-1:0] y
);

  localparam int H_BITS   = fir_coefs_pkg::H_BITS;
  localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;
  localparam int SHIFT    = fir_coefs_pkg::SHIFT;
  localparam int LEVELS   = $clog2(N);
  localparam int LEAVES   = 1 << LEVELS;

  localparam logic signed [ACC_BITS-1:0] ONE  = 1;
  localparam logic signed [ACC_BITS-1:0] HALF = ONE <<< (SHIFT - 1);
  localparam logic signed [ACC_BITS-1:0] TOP  = (ONE <<< (Y_BITS - 1)) - ONE;
  localparam logic signed [ACC_BITS-1:0] BOT  = -(ONE <<< (Y_BITS - 1));

  logic signed [ACC_BITS-1:0] sum [0:LEVELS][0:LEAVES-1];
  logic signed [ACC_BITS-1:0] rounded;

  for (genvar k = 0; k < LEAVES; k++) begin : g_product
    if (k < N) begin : g_tap
      localparam logic signed [H_BITS-1:0] H = fir_coefs_pkg::coef(k);
      wire signed [X_BITS-1:0] x = window[X_BITS*k +: X_BITS];
      always_ff @(posedge clk) sum[0][k] <= ACC_BITS'(x) * ACC_BITS'(H);
    end else begin : g_pad
      always_ff @(posedge clk) sum[0][k] <= '0;
    end
  end

  for (genvar l = 0; l < LEVELS; l++) begin : g_level
    for (genvar i = 0; i < (LEAVES >> (l + 1)); i++) begin : g_adder
      always_ff @(posedge clk) sum[l+1][i] <= sum[l][2*i] + sum[l][2*i+1];
    end
  end

  assign rounded = (sum[LEVELS][0] + HALF) >>> SHIFT;
  always_ff @(posedge clk) begin
    if      (rounded > TOP) y <= Y_BITS'(TOP);
    else if (rounded < BOT) y <= Y_BITS'(BOT);
    else                    y <= Y_BITS'(rounded);
  end

endmodule

`default_nettype wire
