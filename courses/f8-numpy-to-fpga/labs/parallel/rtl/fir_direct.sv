// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_direct: the same filter with no pipeline. All 31 products and all 30
// additions have to settle between one clock edge and the next. It is correct,
// it takes one sample per clock, and it cannot run at a fast clock.
// RFSoC University, F8 module 6.
`default_nettype none

module fir_direct (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  input  wire  signed [15:0] s_data,
  output logic               m_valid,
  output logic signed [15:0] m_data
);

  localparam int N        = fir_coefs_pkg::N_TAPS;
  localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;
  localparam int SHIFT    = fir_coefs_pkg::SHIFT;

  localparam logic signed [ACC_BITS-1:0] HALF = ACC_BITS'(1) <<< (SHIFT - 1);

  logic signed [15:0]         tap [0:N-1];
  logic signed [ACC_BITS-1:0] acc;
  logic signed [ACC_BITS-1:0] rounded;
  logic                       busy;

  always_ff @(posedge clk) begin
    if (rst) begin
      for (int k = 0; k < N; k++) tap[k] <= '0;
      busy    <= 1'b0;
      m_valid <= 1'b0;
    end else begin
      if (s_valid) begin
        tap[0] <= s_data;
        for (int k = 1; k < N; k++) tap[k] <= tap[k-1];
      end
      busy    <= s_valid;
      m_valid <= busy;
    end
  end

  // This looks like the C loop. It is not run 31 times: the tools unroll it into
  // 31 multipliers and a chain of 31 adders, and a sample has to get through all
  // of them before the next clock edge.
  always_comb begin
    acc = HALF;
    for (int k = 0; k < N; k++) acc = acc + ACC_BITS'(tap[k]) * fir_coefs_pkg::coef(k);
  end

  assign rounded = acc >>> SHIFT;
  always_ff @(posedge clk) begin
    if      (rounded >  34'sd32767) m_data <=  16'sd32767;
    else if (rounded < -34'sd32768) m_data <= -16'sd32768;
    else                            m_data <= 16'(rounded);
  end

endmodule

`default_nettype wire
