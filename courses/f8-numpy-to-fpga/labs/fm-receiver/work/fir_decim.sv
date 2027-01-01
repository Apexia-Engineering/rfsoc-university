// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_decim: a low-pass filter that keeps one output in R, with one multiplier.
// Only the outputs that are kept are computed, so N multiplies are spread over R
// input samples. golden.fir_decim() is the model.
// RFSoC University, F8 module 9.
//
// Your turn. The sample memory, the counters and the control flags are done. The
// three steps of the datapath are not:
//   1. Read the sample that tap k multiplies. Samples the filter has not received
//      yet count as zero: `have` says how many it may use.
//   2. Accumulate. first[1] is high with the first product, v[1] with every one.
//      Starting the sum at HALF does the rounding for free.
//   3. Shift and clamp.
// golden.fir_decim() says what comes out, and `make test BLOCK=fir` checks it.
`default_nettype none

module fir_decim #(
  parameter int N         = 128,              // taps, a power of two
  parameter int R         = 8,                // keep one output in R
  parameter int SHIFT     = 18,               // fractional bits in the taps
  parameter     TAPS_FILE = "tables/chan.hex"
) (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  input  wire  signed [15:0] s_data,
  output logic               m_valid,
  output logic signed [15:0] m_data,
  output logic               overrun          // sticky: a new output was due before the last one was done
);

  localparam int AW       = $clog2(N);
  localparam int ACC_BITS = 40;
  localparam logic signed [ACC_BITS-1:0] HALF = ACC_BITS'(1) <<< (SHIFT - 1);

  logic signed [15:0] taps [0:N-1];
  initial $readmemh(TAPS_FILE, taps);

  // The sample memory is twice as long as the filter. New samples keep arriving
  // while an output is being computed, and must not land on ones still to be read.
  logic signed [15:0]         mem [0:2*N-1];
  logic [AW:0]                wr;             // where the next sample goes
  logic [AW:0]                start;          // the newest sample of the output being computed
  logic [AW-1:0]              k;              // which tap
  logic [AW:0]                filled;         // samples since reset, stops at N
  logic [AW:0]                have;           // how many of them this output may use
  logic [$clog2(R)-1:0]       skip;
  logic                       busy;

  logic signed [15:0]         x_q, h_q;
  logic signed [31:0]         p_q;
  logic signed [ACC_BITS-1:0] acc, rounded;
  logic [1:0]                 v, first;       // flags that travel with the data
  logic [2:0]                 last;

  wire due = s_valid && (skip == $clog2(R)'(R - 1));

  always_ff @(posedge clk) begin
    if (s_valid) mem[wr] <= s_data;

    // Read a sample and its tap, multiply, accumulate.
    x_q <= mem[start];                        // TODO 1: always the newest sample
    h_q <= taps[k];
    p_q <= x_q * h_q;
    acc <= HALF + ACC_BITS'(p_q);             // TODO 2: keeps only the last product

    m_data <= 16'(rounded);                   // TODO 3: wraps when the sum is too large

    if (rst) begin
      {wr, start, k, filled, have, skip, busy, v, first, last, m_valid, overrun} <= '0;
    end else begin
      if (s_valid) begin
        wr   <= wr + 1'b1;
        skip <= due ? '0 : skip + 1'b1;
        if (!filled[AW]) filled <= filled + 1'b1;
      end
      if (due) begin
        start   <= wr;
        have    <= filled[AW] ? filled : filled + 1'b1;
        k       <= '0;
        busy    <= 1'b1;
        overrun <= overrun || (busy && (k != '1));
      end else if (busy) begin
        k <= k + 1'b1;
        if (k == '1) busy <= 1'b0;
      end
      v       <= {v[0], busy};
      first   <= {first[0], busy && (k == '0)};
      last    <= {last[1:0], busy && (k == '1)};
      m_valid <= last[2];
    end
  end

  assign rounded = acc >>> SHIFT;

endmodule

`default_nettype wire
