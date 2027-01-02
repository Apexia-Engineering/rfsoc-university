// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_pipe: the 31-tap low-pass filter of fir_coefs_pkg, one sample per clock.
// Every step has its own register, so a result takes 8 clocks to come out and a
// new one starts on every clock. There is no ready: like an ADC, the source
// cannot be told to wait. Gaps in s_valid are fine.
// RFSoC University, F8 modules 5 and 6.
`default_nettype none

module fir_pipe #(
  parameter int X_BITS = 16,
  parameter int Y_BITS = 16
) (
  input  wire                      clk,
  input  wire                      rst,      // synchronous, active high
  input  wire                      s_valid,
  input  wire  signed [X_BITS-1:0] s_data,
  output logic                     m_valid,
  output logic signed [Y_BITS-1:0] m_data
);

  localparam int N        = fir_coefs_pkg::N_TAPS;
  localparam int H_BITS   = fir_coefs_pkg::H_BITS;
  localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;
  localparam int SHIFT    = fir_coefs_pkg::SHIFT;
  localparam int LEVELS   = $clog2(N);       // 5 levels of adders for 31 products
  localparam int LEAVES   = 1 << LEVELS;
  localparam int LATENCY  = LEVELS + 3;      // taps, products, 5 levels, rounding

  localparam logic signed [ACC_BITS-1:0] ONE  = 1;
  localparam logic signed [ACC_BITS-1:0] HALF = ONE <<< (SHIFT - 1);
  localparam logic signed [ACC_BITS-1:0] TOP  = (ONE <<< (Y_BITS - 1)) - ONE;
  localparam logic signed [ACC_BITS-1:0] BOT  = -(ONE <<< (Y_BITS - 1));

  logic signed [X_BITS-1:0]   tap [0:N-1];
  logic signed [ACC_BITS-1:0] sum [0:LEVELS][0:LEAVES-1];
  logic signed [ACC_BITS-1:0] rounded;
  logic        [LATENCY-1:0]  valid;

  // 1. The delay line moves only when a sample arrives.
  always_ff @(posedge clk) begin
    if (rst) begin
      for (int k = 0; k < N; k++) tap[k] <= '0;
    end else if (s_valid) begin
      tap[0] <= s_data;
      for (int k = 1; k < N; k++) tap[k] <= tap[k-1];
    end
  end

  // 2. All 31 products at once. Both sides are widened first, so no bit is lost.
  for (genvar k = 0; k < LEAVES; k++) begin : g_product
    if (k < N) begin : g_tap
      localparam logic signed [H_BITS-1:0] H = fir_coefs_pkg::coef(k);
      always_ff @(posedge clk) sum[0][k] <= ACC_BITS'(tap[k]) * ACC_BITS'(H);
    end else begin : g_pad
      always_ff @(posedge clk) sum[0][k] <= '0;
    end
  end

  // 3. Add in pairs: 32 values become 16, then 8, 4, 2 and 1.
  for (genvar l = 0; l < LEVELS; l++) begin : g_level
    for (genvar i = 0; i < (LEAVES >> (l + 1)); i++) begin : g_adder
      always_ff @(posedge clk) sum[l+1][i] <= sum[l][2*i] + sum[l][2*i+1];
    end
  end

  // 4. Round to nearest, then clamp to the output's range.
  assign rounded = (sum[LEVELS][0] + HALF) >>> SHIFT;
  always_ff @(posedge clk) begin
    if      (rounded > TOP) m_data <= Y_BITS'(TOP);
    else if (rounded < BOT) m_data <= Y_BITS'(BOT);
    else                    m_data <= Y_BITS'(rounded);
  end

  // The valid bit walks through as many registers as its sample does.
  always_ff @(posedge clk) begin
    if (rst) valid <= '0;
    else     valid <= {valid[LATENCY-2:0], s_valid};
  end
  assign m_valid = valid[LATENCY-1];

endmodule

`default_nettype wire
