// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_xfft: drives an instance of the AMD FFT core called xfft_0. It sends one
// configuration word, waits until it is taken, streams the frames in stimulus.txt
// back to back, and writes every output beat to output.txt. The checking is done in
// Python. RFSoC University, F4 module 6.
//
// The core: 256 points, pipelined streaming, 16-bit fixed point, scaled, natural
// order, with XK_INDEX and OVFLO (see labs/xfft-vivado/build.tcl).
`timescale 1ns / 1ps
module tb_xfft;
  localparam int N = 256;
  localparam int FRAMES = 4;

  logic aclk = 1'b0;
  logic [15:0] cfg_word [0:0];
  logic [31:0] stimulus [0:N*FRAMES-1];

  logic s_axis_config_tvalid = 1'b0, s_axis_config_tready;
  logic [31:0] s_axis_data_tdata = '0;
  logic s_axis_data_tvalid = 1'b0, s_axis_data_tready, s_axis_data_tlast = 1'b0;
  logic [31:0] m_axis_data_tdata;
  logic [15:0] m_axis_data_tuser;          // XK_INDEX in bits 7 to 0, OVFLO in bit 8
  logic m_axis_data_tvalid, m_axis_data_tlast;
  logic [7:0] m_axis_status_tdata;
  logic m_axis_status_tvalid;
  logic event_frame_started, event_tlast_unexpected, event_tlast_missing, event_fft_overflow;
  logic event_status_channel_halt, event_data_in_channel_halt, event_data_out_channel_halt;

  always #2 aclk = ~aclk;                  // 250 MHz

  xfft_0 dut (
      .aclk(aclk),
      .s_axis_config_tdata(cfg_word[0]), .s_axis_config_tvalid(s_axis_config_tvalid), .s_axis_config_tready(s_axis_config_tready),
      .s_axis_data_tdata(s_axis_data_tdata), .s_axis_data_tvalid(s_axis_data_tvalid),
      .s_axis_data_tready(s_axis_data_tready), .s_axis_data_tlast(s_axis_data_tlast),
      .m_axis_data_tdata(m_axis_data_tdata), .m_axis_data_tuser(m_axis_data_tuser), .m_axis_data_tvalid(m_axis_data_tvalid),
      .m_axis_data_tready(1'b1), .m_axis_data_tlast(m_axis_data_tlast),
      .m_axis_status_tdata(m_axis_status_tdata), .m_axis_status_tvalid(m_axis_status_tvalid), .m_axis_status_tready(1'b1),
      .event_frame_started(event_frame_started), .event_tlast_unexpected(event_tlast_unexpected),
      .event_tlast_missing(event_tlast_missing), .event_fft_overflow(event_fft_overflow),
      .event_status_channel_halt(event_status_channel_halt), .event_data_in_channel_halt(event_data_in_channel_halt),
      .event_data_out_channel_halt(event_data_out_channel_halt)
  );

  integer sent = 0, got = 0, fd, clocks = 0, first_in = -1, first_out = -1, bad_tlast = 0;

  initial begin
    $readmemh("config.txt", cfg_word);
    $readmemh("stimulus.txt", stimulus);
    fd = $fopen("output.txt", "w");
    repeat (10) @(negedge aclk);

    // The configuration must be in before the first data beat, or the first frame
    // runs with the core's default schedule.
    s_axis_config_tvalid = 1'b1;
    do @(negedge aclk); while (!s_axis_config_tready);
    @(negedge aclk) s_axis_config_tvalid = 1'b0;
    repeat (2) @(negedge aclk);

    while (sent < N * FRAMES) begin
      s_axis_data_tvalid = 1'b1;
      s_axis_data_tdata  = stimulus[sent];
      s_axis_data_tlast  = (sent % N == N - 1);
      #1 if (s_axis_data_tready) begin     // this beat is taken at the next rising edge
        if (sent == 0) first_in = clocks;
        sent = sent + 1;
      end
      @(negedge aclk);
    end
    s_axis_data_tvalid = 1'b0;
    s_axis_data_tlast  = 1'b0;
  end

  always @(posedge aclk) begin
    clocks <= clocks + 1;
    if (event_tlast_unexpected || event_tlast_missing) bad_tlast <= bad_tlast + 1;
    if (m_axis_data_tvalid) begin
      if (got == 0) first_out <= clocks;
      $fwrite(fd, "%h %h %b\n", m_axis_data_tuser, m_axis_data_tdata, m_axis_data_tlast);
      got <= got + 1;
    end
    if (got == N * FRAMES) begin
      $fclose(fd);
      $display("tb_xfft: %0d beats out, first output %0d clocks after the first input, tlast events %0d", got, first_out - first_in, bad_tlast);
      $finish;
    end
    if (clocks > 20000) begin
      $display("tb_xfft: TIMEOUT after %0d clocks, %0d beats in, %0d out", clocks, sent, got);
      $finish;
    end
  end
endmodule
