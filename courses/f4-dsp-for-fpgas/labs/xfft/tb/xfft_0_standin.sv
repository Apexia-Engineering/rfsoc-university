// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// xfft_0 (stand-in): NOT the AMD core. A slow, real-number DFT behind the same
// ports, written from PG109, so that the testbench and the Python around it can be
// tested with a free simulator. Its latency and its rounding are its own; only its
// interface, scaling rule, output order and overflow flag follow PG109. In
// labs/xfft-vivado, build.tcl generates the real xfft_0 and this file is not used.
`timescale 1ns / 1ps
module xfft_0 (
    input  logic        aclk,
    input  logic [15:0] s_axis_config_tdata,
    input  logic        s_axis_config_tvalid,
    output logic        s_axis_config_tready,
    input  logic [31:0] s_axis_data_tdata,
    input  logic        s_axis_data_tvalid,
    output logic        s_axis_data_tready,
    input  logic        s_axis_data_tlast,
    output logic [31:0] m_axis_data_tdata,
    output logic [15:0] m_axis_data_tuser,
    output logic        m_axis_data_tvalid,
    input  logic        m_axis_data_tready,
    output logic        m_axis_data_tlast,
    output logic [7:0]  m_axis_status_tdata,
    output logic        m_axis_status_tvalid,
    input  logic        m_axis_status_tready,
    output logic        event_frame_started,
    output logic        event_tlast_unexpected,
    output logic        event_tlast_missing,
    output logic        event_fft_overflow,
    output logic        event_status_channel_halt,
    output logic        event_data_in_channel_halt,
    output logic        event_data_out_channel_halt
);
  localparam int N = 256;
  localparam real PI = 3.14159265358979323846;

  // Power-on values from PG109: forward, and a total scaling of 1/N.
  logic [15:0] cfg = {7'b0, 8'b10101010, 1'b1};
  real xr [0:N-1], xi [0:N-1];
  logic [31:0] result [0:N-1];
  integer n_in = 0, n_out = N, shift, i, k;
  logic over = 1'b0;
  real ar, ai, c, s, scale;

  assign s_axis_config_tready = 1'b1;
  assign s_axis_data_tready = (n_out == N) || (n_in < N - 1);  // hold the last beat until the output is free
  assign event_status_channel_halt = 1'b0;
  assign event_data_in_channel_halt = 1'b0;
  assign event_data_out_channel_halt = 1'b0;
  assign m_axis_status_tdata = {7'b0, over};

  // {overflow, 16-bit value}. PG109: an overflow wraps, it does not clamp.
  function automatic logic [16:0] to16(input real v);
    integer q;
    q = (v >= 0.0) ? $rtoi(v + 0.5) : -$rtoi(-v + 0.5);
    return {(q > 32767) || (q < -32768), q[15:0]};
  endfunction

  logic [16:0] q_re, q_im;
  always @(posedge aclk) begin
    event_frame_started    <= 1'b0;
    event_tlast_unexpected <= 1'b0;
    event_tlast_missing    <= 1'b0;
    m_axis_status_tvalid   <= 1'b0;
    if (s_axis_config_tvalid) cfg <= s_axis_config_tdata;

    if (n_out < N && (!m_axis_data_tvalid || m_axis_data_tready)) begin
      m_axis_data_tdata  <= result[n_out];
      m_axis_data_tuser  <= {7'b0, over, n_out[7:0]};
      m_axis_data_tlast  <= (n_out == N - 1);
      m_axis_data_tvalid <= 1'b1;
      event_fft_overflow <= over;
      n_out = n_out + 1;
    end else if (m_axis_data_tready) begin
      m_axis_data_tvalid <= 1'b0;
      event_fft_overflow <= 1'b0;
    end

    if (s_axis_data_tvalid && s_axis_data_tready) begin
      xr[n_in] = $itor($signed(s_axis_data_tdata[15:0]));
      xi[n_in] = $itor($signed(s_axis_data_tdata[31:16]));
      event_frame_started    <= (n_in == 0);
      event_tlast_unexpected <= s_axis_data_tlast && (n_in != N - 1);
      event_tlast_missing    <= !s_axis_data_tlast && (n_in == N - 1);
      n_in = n_in + 1;
      if (n_in == N) begin
        shift = cfg[2:1] + cfg[4:3] + cfg[6:5] + cfg[8:7];
        scale = 1.0 / $itor(1 << shift);
        over  = 1'b0;
        for (k = 0; k < N; k = k + 1) begin
          ar = 0.0;
          ai = 0.0;
          for (i = 0; i < N; i = i + 1) begin
            c  = $cos(2.0 * PI * $itor((i * k) % N) / $itor(N));
            s  = (cfg[0] ? -1.0 : 1.0) * $sin(2.0 * PI * $itor((i * k) % N) / $itor(N));
            ar = ar + xr[i] * c - xi[i] * s;
            ai = ai + xr[i] * s + xi[i] * c;
          end
          q_re = to16(ar * scale);
          q_im = to16(ai * scale);
          result[k] = {q_im[15:0], q_re[15:0]};
          over = over | q_re[16] | q_im[16];
        end
        n_in  = 0;
        n_out = 0;
        m_axis_status_tvalid <= 1'b1;
      end
    end
  end

  initial begin
    m_axis_data_tvalid = 1'b0;
    m_axis_data_tlast  = 1'b0;
    event_fft_overflow = 1'b0;
  end
endmodule
