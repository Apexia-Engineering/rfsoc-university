// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_par4: the 31-tap filter at four samples per clock.
// The data bus carries four consecutive samples, the oldest in the low bits, as
// the RF data converter delivers them.
// RFSoC University, F8 module 6.
//
// Your turn. This version gives each lane a delay line of its own, which is what
// most people write first. It has the right number of multipliers, it accepts
// four samples per clock, and it computes the wrong thing.
//   1. Work out on paper which 31 samples the output for input j of a beat needs.
//   2. Replace the four delay lines with one shared history that is long enough
//      for every lane, and moves by P places per beat.
//   3. Give lane j its window from that history.
`default_nettype none

module fir_par4 #(
  parameter int P = 4                        // samples per clock
) (
  input  wire             clk,
  input  wire             rst,
  input  wire             s_valid,
  input  wire [P*16-1:0]  s_data,
  output logic            m_valid,
  output wire [P*16-1:0]  m_data
);

  localparam int N       = fir_coefs_pkg::N_TAPS;
  localparam int LATENCY = $clog2(N) + 3;

  logic [LATENCY-1:0] valid;

  for (genvar j = 0; j < P; j++) begin : g_lane
    logic signed [15:0] hist [0:N-1];        // TODO: one history for all lanes
    wire [N*16-1:0]     window;
    always_ff @(posedge clk) begin
      if (rst) begin
        for (int i = 0; i < N; i++) hist[i] <= '0;
      end else if (s_valid) begin
        hist[0] <= s_data[16*j +: 16];
        for (int i = 1; i < N; i++) hist[i] <= hist[i-1];
      end
    end
    for (genvar k = 0; k < N; k++) begin : g_tap
      assign window[16*k +: 16] = hist[k];   // TODO: which 31 samples does lane j need?
    end
    fir_core core (.clk, .window, .y(m_data[16*j +: 16]));
  end

  always_ff @(posedge clk) begin
    if (rst) valid <= '0;
    else     valid <= {valid[LATENCY-2:0], s_valid};
  end
  assign m_valid = valid[LATENCY-1];

endmodule

`default_nettype wire
