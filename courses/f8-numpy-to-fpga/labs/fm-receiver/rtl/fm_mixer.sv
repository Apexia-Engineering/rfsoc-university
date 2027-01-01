// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fm_mixer: moves the wanted station to 0 Hz. A 32-bit phase register steps by
// INC on every sample and wraps, and its top 10 bits look up a sine table.
// golden.mixer() is the model. Given complete: read it before you write the rest.
// RFSoC University, F8 module 9.
`default_nettype none

module fm_mixer #(
  parameter logic [31:0] INC       = 32'hDEAA_AAAB,   // -250 kHz at 1.92 MSPS
  parameter              SINE_FILE = "tables/sine.hex"
) (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  input  wire  signed [15:0] s_i,
  input  wire  signed [15:0] s_q,
  output logic               m_valid,
  output logic signed [15:0] m_i,
  output logic signed [15:0] m_q
);

  logic signed [15:0] sine [0:1023];
  initial $readmemh(SINE_FILE, sine);

  logic        [31:0] phase;
  logic signed [15:0] s, c, i1, q1;
  logic signed [32:0] re, im;        // two 32-bit products added: 33 bits
  logic               v1, v2;

  function automatic logic signed [15:0] round_clamp(input logic signed [32:0] v);
    logic signed [32:0] r;
    r = (v + 33'sd16384) >>> 15;     // a product of two 15-bit fractions has 30 of them
    if      (r >  33'sd32767) round_clamp =  16'sd32767;
    else if (r < -33'sd32768) round_clamp = -16'sd32768;
    else                      round_clamp = 16'(r);
  endfunction

  always_ff @(posedge clk) begin
    // 1. Look up sine and cosine for this sample. Cosine is a quarter turn ahead.
    if (s_valid) begin
      s  <= sine[phase[31:22]];
      c  <= sine[phase[31:22] + 10'd256];
      i1 <= s_i;
      q1 <= s_q;
    end
    // 2. Complex multiply.
    re <= 33'(i1) * 33'(c) - 33'(q1) * 33'(s);
    im <= 33'(i1) * 33'(s) + 33'(q1) * 33'(c);
    // 3. Round and clamp.
    m_i <= round_clamp(re);
    m_q <= round_clamp(im);

    if (rst) begin
      phase <= '0;
      {v1, v2, m_valid} <= '0;
    end else begin
      if (s_valid) phase <= phase + INC;
      {m_valid, v2, v1} <= {v2, v1, s_valid};
    end
  end

endmodule

`default_nettype wire
