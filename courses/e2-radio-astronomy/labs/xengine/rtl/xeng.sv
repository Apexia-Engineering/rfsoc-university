// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Cross-multiply two inputs channel by channel, and accumulate acc_len spectra.
//
// The channels of one spectrum arrive in order, one per valid clock. in_chan0 marks channel 0.
// For each channel the block adds up
//   aa = |a|^2        bb = |b|^2        ab = a x conj(b)
// and presents the sums once, during the last spectrum of the accumulation. A new accumulation starts
// with the next spectrum, so no data is lost. Needs 3 channels or more, so that a channel's sum is
// back in the memory before the same channel comes round again.
module xeng #(
    parameter int W     = 4,
    parameter int NCH   = 16,
    parameter int ACC_W = 32
) (
    input  logic                           clk,
    input  logic                           rst,
    input  logic        [            15:0] acc_len,    // spectra in one accumulation, 1 or more
    input  logic                           in_valid,
    input  logic                           in_chan0,
    input  logic signed [           W-1:0] a_re,
    input  logic signed [           W-1:0] a_im,
    input  logic signed [           W-1:0] b_re,
    input  logic signed [           W-1:0] b_im,
    output logic                           out_valid,
    output logic        [$clog2(NCH)-1:0]  out_chan,
    output logic signed [       ACC_W-1:0] aa,
    output logic signed [       ACC_W-1:0] bb,
    output logic signed [       ACC_W-1:0] ab_re,
    output logic signed [       ACC_W-1:0] ab_im
);

  localparam int CW = $clog2(NCH);
  localparam int PW = 2 * W + 1;

  // Which channel is this, and which spectrum of the accumulation?
  logic [CW-1:0] chan, chan_q;
  logic [15:0] spec;
  logic running, go, first, last;

  assign go = in_valid && (running || in_chan0);
  always_comb chan = in_chan0 ? '0 : chan_q;

  always_ff @(posedge clk) begin
    if (go) begin
      running <= 1'b1;
      chan_q  <= chan + 1'b1;
      if (chan == CW'(NCH - 1)) spec <= (spec == acc_len - 16'd1) ? '0 : spec + 16'd1;
    end
    if (rst) begin
      running <= 1'b0;
      spec    <= '0;
      chan_q  <= '0;
    end
  end
  assign first = spec == '0;
  assign last  = spec == acc_len - 16'd1;

  // Products, and the old sums from memory, one clock later.
  logic [4*ACC_W-1:0] mem[NCH];
  logic signed [ACC_W-1:0] o_aa, o_bb, o_re, o_im, s_aa, s_bb, s_re, s_im;
  logic signed [PW-1:0] p_aa, p_bb, p_re, p_im;
  logic [CW-1:0] chan1;
  logic v1, first1, last1;

  always_ff @(posedge clk) begin
    p_aa                     <= a_re * a_re + a_im * a_im;
    p_bb                     <= b_re * b_re + b_im * b_im;
    // TASK 3: this is a x b. Make it a x conj(b).
    p_re                     <= a_re * b_re - a_im * b_im;
    p_im                     <= a_im * b_re + a_re * b_im;
    {o_aa, o_bb, o_re, o_im} <= mem[chan];
    chan1                    <= chan;
    first1                   <= first;
    last1                    <= last;
    v1                       <= go && !rst;
  end

  // TASK 4: this adds to the old sums for ever. The first spectrum of an accumulation (first1)
  // must replace what the memory holds.
  assign s_aa = o_aa + ACC_W'(p_aa);
  assign s_bb = o_bb + ACC_W'(p_bb);
  assign s_re = o_re + ACC_W'(p_re);
  assign s_im = o_im + ACC_W'(p_im);

  always_ff @(posedge clk) begin
    if (v1) mem[chan1] <= {s_aa, s_bb, s_re, s_im};
    out_valid <= v1 && last1 && !rst;
    out_chan  <= chan1;
    aa        <= s_aa;
    bb        <= s_bb;
    ab_re     <= s_re;
    ab_im     <= s_im;
  end

endmodule
