// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_par4: the 31-tap filter at four samples per clock.
// The data bus carries four consecutive samples, the oldest in the low bits, as
// the RF data converter delivers them.
// RFSoC University, F8 module 6. Reference answer.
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
  localparam int DEPTH   = N + P - 1;        // the oldest lane's window starts P-1 samples back
  localparam int LATENCY = $clog2(N) + 3;

  logic signed [15:0]        hist [0:DEPTH-1];   // hist[0] is the newest sample of all
  logic        [LATENCY-1:0] valid;

  // One shared history. Each clock, every sample moves back by P places.
  always_ff @(posedge clk) begin
    if (rst) begin
      for (int i = 0; i < DEPTH; i++) hist[i] <= '0;
      valid <= '0;
    end else begin
      if (s_valid) begin
        for (int i = 0; i < P; i++)     hist[P-1-i] <= s_data[16*i +: 16];
        for (int i = P; i < DEPTH; i++) hist[i]     <= hist[i-P];
      end
      valid <= {valid[LATENCY-2:0], s_valid};
    end
  end

  // Lane j produces the output for input j of the beat, so its window starts
  // at that sample: P-1-j places back from the newest.
  for (genvar j = 0; j < P; j++) begin : g_lane
    wire [N*16-1:0] window;
    for (genvar k = 0; k < N; k++) begin : g_tap
      assign window[16*k +: 16] = hist[P-1-j+k];
    end
    fir_core core (.clk, .window, .y(m_data[16*j +: 16]));
  end

  assign m_valid = valid[LATENCY-1];

endmodule

`default_nettype wire
