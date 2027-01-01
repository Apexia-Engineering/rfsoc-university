// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fm_rx: the FM broadcast receiver. 1.92 MSPS I/Q in, 48 kSPS audio out.
// The clock must run at least 16 times faster than the input samples arrive.
// RFSoC University, F8 module 9. Given complete: it only connects the blocks.
`default_nettype none

module fm_rx #(
  parameter SINE_FILE  = "tables/sine.hex",
  parameter CHAN_FILE  = "tables/chan.hex",
  parameter AUDIO_FILE = "tables/audio.hex"
) (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,
  input  wire  signed [15:0] s_i,
  input  wire  signed [15:0] s_q,
  output logic               m_valid,
  output logic signed [15:0] m_audio,
  output wire                overrun          // sticky: the clock is too slow for the sample rate
);

  logic               mix_v, chan_v, disc_v, wide_v;
  logic signed [15:0] mix_i, mix_q, chan_i, chan_q, disc, wide;
  logic               over_i, over_q, over_a;

  fm_mixer #(.SINE_FILE(SINE_FILE)) mixer (
    .clk, .rst, .s_valid, .s_i, .s_q, .m_valid(mix_v), .m_i(mix_i), .m_q(mix_q));

  fir_decim #(.N(128), .R(8), .SHIFT(18), .TAPS_FILE(CHAN_FILE)) chan_filter_i (
    .clk, .rst, .s_valid(mix_v), .s_data(mix_i), .m_valid(chan_v), .m_data(chan_i), .overrun(over_i));

  // The Q filter runs in step with the I filter, so one of the two valids is enough.
  logic unused_valid;
  fir_decim #(.N(128), .R(8), .SHIFT(18), .TAPS_FILE(CHAN_FILE)) chan_filter_q (
    .clk, .rst, .s_valid(mix_v), .s_data(mix_q), .m_valid(unused_valid), .m_data(chan_q), .overrun(over_q));

  fm_discriminator discriminator (
    .clk, .rst, .s_valid(chan_v), .s_i(chan_i), .s_q(chan_q), .m_valid(disc_v), .m_data(disc));

  fir_decim #(.N(256), .R(5), .SHIFT(17), .TAPS_FILE(AUDIO_FILE)) audio_filter (
    .clk, .rst, .s_valid(disc_v), .s_data(disc), .m_valid(wide_v), .m_data(wide), .overrun(over_a));

  deemphasis deemph (
    .clk, .rst, .s_valid(wide_v), .s_data(wide), .m_valid, .m_data(m_audio));

  assign overrun = over_i | over_q | over_a;

endmodule

`default_nettype wire
