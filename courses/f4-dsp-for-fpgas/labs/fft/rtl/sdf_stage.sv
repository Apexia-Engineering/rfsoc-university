// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sdf_stage: one stage of a single-path delay feedback FFT (radix-2, decimation in
// frequency). RFSoC University, F4 module 6.
//
// Write the two halves of the butterfly. old is the sample from D clocks ago.
//   First half  (second = 0): store the new sample, and send out what the delay line
//                             gives back: the differences of the block before.
//   Second half (second = 1): old and the new sample are a pair. Send out half their
//                             sum, and store half their difference, old minus new.
// halve() does the division and the rounding. Mind the widths: a sum of two 16-bit
// numbers needs 17.
module sdf_stage
  import fft_pkg::*;
#(
    parameter int D_LOG2 = 3                       // delay line of D = 2**D_LOG2 samples
) (
    input  logic               clk,
    input  logic               start_i,            // high with the first sample of a frame
    input  logic signed [15:0] re_i,
    input  logic signed [15:0] im_i,
    output logic               start_o,            // start_i, D + 3 clocks later
    output logic signed [15:0] re_o,
    output logic signed [15:0] im_o
);
  localparam int D = 1 << D_LOG2;

  // v / 2, an exact half to the even neighbour, and clamped: (max - min) / 2 rounds
  // up to one more than 16 bits can hold.
  function automatic logic signed [15:0] halve(input logic signed [16:0] v);
    logic signed [16:0] h;
    h = v >>> 1;
    if ((v & 17'sd3) == 17'sd3) h = h + 17'sd1;    // odd, and the even neighbour is above
    if (h > 17'sd32767) h = 17'sd32767;
    return 16'(h);
  endfunction

  // A product with 16 fraction bits back to 16 bits: round to even, then clamp.
  function automatic logic signed [15:0] narrow(input logic signed [34:0] v);
    logic signed [35:0] s;
    logic signed [19:0] q;
    s    = 36'(v) + 36'sd32768;
    q    = s[35:16];
    q[0] = q[0] & ~(v[15:0] == 16'h8000);
    if (q > 20'sd32767) return 16'sh7FFF;
    if (q < -20'sd32768) return 16'sh8000;
    return q[15:0];
  endfunction

  logic [D_LOG2:0] cnt = '0;                       // where the sample is in a block of 2D
  logic [D_LOG2:0] pos;
  logic second;                                    // the second half of the block
  logic [D-1:0][15:0] dl_re, dl_im;                // the delay line
  logic signed [15:0] old_re, old_im;              // what it gives back, D clocks later
  logic signed [15:0] push_re, push_im;            // what goes into it
  logic signed [15:0] out_re, out_im;              // what goes to the twiddle multiplier
  logic signed [15:0] u_re, u_im;
  logic signed [17:0] w_re, w_im;
  logic signed [33:0] p_rr, p_ii, p_ri, p_ir;
  logic [D+2:0] start_q = '0;

  assign pos    = start_i ? '0 : cnt;
  assign second = pos[D_LOG2];
  assign old_re = dl_re[D-1];
  assign old_im = dl_im[D-1];

  always_comb begin
    push_re = re_i;                                // your butterfly
    push_im = im_i;
    out_re  = old_re;
    out_im  = old_im;
  end

  // The twiddle exp(-2j*pi*k/(2D)) goes with the differences; the sums get exactly 1.
  int k;
  always_comb k = second ? 0 : (int'(pos) * (TW_N / D));

  always_ff @(posedge clk) begin
    cnt     <= pos + 1'b1;
    start_q <= {start_q[D+1:0], start_i};
    dl_re   <= (16 * D)'({dl_re, push_re});        // shift by one sample
    dl_im   <= (16 * D)'({dl_im, push_im});

    u_re <= out_re;
    u_im <= out_im;
    w_re <= TW_RE[18*k+:18];
    w_im <= TW_IM[18*k+:18];

    p_rr <= u_re * w_re;
    p_ii <= u_im * w_im;
    p_ri <= u_re * w_im;
    p_ir <= u_im * w_re;

    re_o <= narrow(35'(p_rr) - 35'(p_ii));
    im_o <= narrow(35'(p_ri) + 35'(p_ir));
  end

  assign start_o = start_q[D+2];
endmodule
