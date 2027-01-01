// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_serial: the same filter with one multiplier, used 31 times per sample.
// This is the loop a processor runs, built as hardware: a memory for the last
// 32 samples, a counter that walks through the taps, and one accumulator. It
// takes a new sample every 31 clocks, so it needs s_ready to hold the source.
// RFSoC University, F8 module 6.
`default_nettype none

module fir_serial (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  output logic               s_ready,
  input  wire  signed [15:0] s_data,
  output logic               m_valid,
  output logic signed [15:0] m_data
);

  localparam int ACC_BITS = fir_coefs_pkg::ACC_BITS;
  localparam int SHIFT    = fir_coefs_pkg::SHIFT;
  localparam logic [4:0] LAST = 5'(fir_coefs_pkg::N_TAPS - 1);   // 30
  localparam logic signed [ACC_BITS-1:0] HALF = ACC_BITS'(1) <<< (SHIFT - 1);

  logic signed [15:0]         mem [0:31];  // a ring: one address per sample
  logic        [4:0]          newest;      // where the newest sample sits
  logic        [4:0]          k;           // which tap is being read
  logic        [5:0]          filled;      // samples taken since reset, up to 32
  logic                       busy;

  // One register after each step: read, multiply, accumulate, round.
  logic signed [15:0]         x_q, h_q;
  logic signed [31:0]         p_q;
  logic signed [ACC_BITS-1:0] acc, rounded;
  logic                       run1, run2, first1, first2, last1, last2, done;

  assign s_ready = !busy || (k == LAST);     // the last read and the next write share a clock

  always_ff @(posedge clk) begin
    if (s_valid && s_ready) mem[newest + 5'd1] <= s_data;
    // A memory has no reset: after one, old samples are still in there. Read them as zero.
    x_q <= (6'(k) < filled) ? mem[newest - k] : '0;
    h_q <= fir_coefs_pkg::coef(int'(k));
    p_q <= x_q * h_q;
    if (run2) acc <= (first2 ? HALF : acc) + ACC_BITS'(p_q);

    if (rst) begin
      newest <= '0;
      filled <= '0;
      k      <= '0;
      busy   <= 1'b0;
      {run1, run2, first1, first2, last1, last2, done, m_valid} <= '0;
    end else begin
      if (s_valid && s_ready) begin
        newest <= newest + 5'd1;
        if (!filled[5]) filled <= filled + 6'd1;
        k      <= '0;
        busy   <= 1'b1;
      end else if (busy) begin
        k <= k + 5'd1;
        if (k == LAST) busy <= 1'b0;
      end
      {run2, run1}     <= {run1, busy};
      {first2, first1} <= {first1, busy && (k == 0)};
      {last2, last1}   <= {last1, busy && (k == LAST)};
      done    <= last2;
      m_valid <= done;
    end

    if      (rounded >  34'sd32767) m_data <=  16'sd32767;
    else if (rounded < -34'sd32768) m_data <= -16'sd32768;
    else                            m_data <= 16'(rounded);
  end

  assign rounded = acc >>> SHIFT;

endmodule

`default_nettype wire
