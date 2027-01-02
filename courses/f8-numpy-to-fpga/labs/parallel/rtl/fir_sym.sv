// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_sym: the pipelined filter with half the multipliers. The taps read the
// same forwards and backwards, so the two samples that share a tap are added
// first and multiplied once: 15 pairs and the middle tap, 16 products.
// RFSoC University, F8 module 6.
`default_nettype none

module fir_sym (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  input  wire  signed [15:0] s_data,
  output logic               m_valid,
  output logic signed [15:0] m_data
);

  localparam int N        = fir_coefs_pkg::N_TAPS;
  localparam int H_BITS   = fir_coefs_pkg::H_BITS;
  localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;
  localparam int SHIFT    = fir_coefs_pkg::SHIFT;
  localparam int HALF_N   = (N + 1) / 2;     // 16
  localparam int LEVELS   = $clog2(HALF_N);  // 4
  localparam int LATENCY  = LEVELS + 4;      // taps, pair sums, products, 4 levels, rounding

  localparam logic signed [ACC_BITS-1:0] HALF = ACC_BITS'(1) <<< (SHIFT - 1);

  logic signed [15:0]         tap  [0:N-1];
  logic signed [16:0]         pair [0:HALF_N-1];   // one more bit: a sum of two samples
  logic signed [ACC_BITS-1:0] sum  [0:LEVELS][0:HALF_N-1];
  logic signed [ACC_BITS-1:0] rounded;
  logic        [LATENCY-1:0]  valid;

  always_ff @(posedge clk) begin
    if (rst) begin
      for (int k = 0; k < N; k++) tap[k] <= '0;
      valid <= '0;
    end else begin
      if (s_valid) begin
        tap[0] <= s_data;
        for (int k = 1; k < N; k++) tap[k] <= tap[k-1];
      end
      valid <= {valid[LATENCY-2:0], s_valid};
    end
  end

  for (genvar k = 0; k < HALF_N; k++) begin : g_product
    localparam logic signed [H_BITS-1:0] H = fir_coefs_pkg::coef(k);
    if (k < HALF_N - 1) begin : g_pair
      always_ff @(posedge clk) pair[k] <= 17'(tap[k]) + 17'(tap[N-1-k]);
    end else begin : g_middle
      always_ff @(posedge clk) pair[k] <= 17'(tap[k]);
    end
    always_ff @(posedge clk) sum[0][k] <= ACC_BITS'(pair[k]) * ACC_BITS'(H);
  end

  for (genvar l = 0; l < LEVELS; l++) begin : g_level
    for (genvar i = 0; i < (HALF_N >> (l + 1)); i++) begin : g_adder
      always_ff @(posedge clk) sum[l+1][i] <= sum[l][2*i] + sum[l][2*i+1];
    end
  end

  assign rounded = (sum[LEVELS][0] + HALF) >>> SHIFT;
  always_ff @(posedge clk) begin
    if      (rounded >  34'sd32767) m_data <=  16'sd32767;
    else if (rounded < -34'sd32768) m_data <= -16'sd32768;
    else                            m_data <= 16'(rounded);
  end
  assign m_valid = valid[LATENCY-1];

endmodule

`default_nettype wire
