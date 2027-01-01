// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// spectrum_core: the Tier 1 capstone instrument in one module.
//
//   complex samples, one per clock -> Hann window -> N-point FFT -> |X|^2
//   -> average of 2^k frames -> RAM -> AXI4-Lite
//
// This file holds wiring only, in plain Verilog-2001, because a Vivado block
// design accepts a module reference only if its top level is Verilog or VHDL.
// Everything below it is SystemVerilog.
//
// One clock. Run aclk at the sample rate, 307.2 MHz in the capstone, and let
// an AXI SmartConnect or AXI Clock Converter bring the processor's AXI4-Lite
// bus into this clock domain.

`default_nettype none

module spectrum_core #(
  parameter integer N = 4096             // FFT length: a power of two, 16 to 4096
) (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis:s_axi, ASSOCIATED_RESET aresetn" *)
  input  wire        aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire        aresetn,            // synchronous to aclk, active low

  // Samples: I in bits 15:0, Q in bits 31:16, both Q1.15 two's complement.
  // tready is always 1. The ADC behind this port cannot wait, so the core never asks it to.
  input  wire [31:0] s_axis_tdata,
  input  wire        s_axis_tvalid,
  output wire        s_axis_tready,

  // From anything in front of the core that can lose samples, such as a FIFO's
  // overflow output. One clock high is enough. Tie to 0 if there is nothing.
  input  wire        overflow_in,

  // AXI4-Lite registers and averaged power: map in README.md, model/regs.py, sw/spectrum_regs.h
  input  wire [15:0] s_axi_awaddr,
  input  wire [2:0]  s_axi_awprot,
  input  wire        s_axi_awvalid,
  output wire        s_axi_awready,
  input  wire [31:0] s_axi_wdata,
  input  wire [3:0]  s_axi_wstrb,
  input  wire        s_axi_wvalid,
  output wire        s_axi_wready,
  output wire [1:0]  s_axi_bresp,
  output wire        s_axi_bvalid,
  input  wire        s_axi_bready,
  input  wire [15:0] s_axi_araddr,
  input  wire [2:0]  s_axi_arprot,
  input  wire        s_axi_arvalid,
  output wire        s_axi_arready,
  output wire [31:0] s_axi_rdata,
  output wire [1:0]  s_axi_rresp,
  output wire        s_axi_rvalid,
  input  wire        s_axi_rready,

  // Same as STATUS bit 1, done: high from the end of a run until the next start.
  (* X_INTERFACE_INFO = "xilinx.com:signal:interrupt:1.0 irq INTERRUPT" *)
  (* X_INTERFACE_PARAMETER = "SENSITIVITY LEVEL_HIGH" *)
  output wire        irq
);

  // Control and status
  wire        rst;                       // aresetn or the soft reset bit, registered, active high
  wire        start;                     // one clock
  wire [4:0]  avg_log2;                  // k, as written by software
  wire [4:0]  run_log2;                  // k, held for the run in progress
  wire        busy;
  wire        done;
  wire        run_done;                  // one clock: the last average is in the RAM
  wire        gap_seen;
  wire        overflow_seen;
  wire [16:0] frames;
  wire [15:0] peak_bin;

  // Samples of a run, framed
  wire               smp_valid, smp_sof;
  wire [15:0]        smp_index;
  wire signed [15:0] smp_i, smp_q;
  // Windowed samples, spectrum, power
  wire               win_valid, win_sof;
  wire signed [23:0] win_re, win_im;
  wire               fft_valid, fft_sof;
  wire signed [23:0] fft_re, fft_im;
  wire               pwr_valid, pwr_sof;
  wire [47:0]        pwr;
  // Read port of the average RAM, for AXI4-Lite
  wire [15:0]        rd_bin;
  wire [63:0]        rd_data;

  assign irq = done;

  spectrum_ctrl #(.N(N)) u_ctrl (
    .clk(aclk), .rst(rst),
    .s_axis_tdata(s_axis_tdata), .s_axis_tvalid(s_axis_tvalid), .s_axis_tready(s_axis_tready),
    .overflow_in(overflow_in),
    .start(start), .avg_log2(avg_log2), .run_done(run_done),
    .run_log2(run_log2), .busy(busy), .done(done),
    .gap_seen(gap_seen), .overflow_seen(overflow_seen),
    .out_valid(smp_valid), .out_sof(smp_sof), .out_index(smp_index), .out_i(smp_i), .out_q(smp_q)
  );

  hann_window #(.N(N)) u_window (
    .clk(aclk), .rst(rst),
    .in_valid(smp_valid), .in_sof(smp_sof), .in_index(smp_index), .in_i(smp_i), .in_q(smp_q),
    .out_valid(win_valid), .out_sof(win_sof), .out_re(win_re), .out_im(win_im)
  );

  fft_sdf #(.N(N)) u_fft (
    .clk(aclk), .rst(rst),
    .in_valid(win_valid), .in_sof(win_sof), .in_re(win_re), .in_im(win_im),
    .out_valid(fft_valid), .out_sof(fft_sof), .out_re(fft_re), .out_im(fft_im)
  );

  power_calc u_power (
    .clk(aclk), .rst(rst),
    .in_valid(fft_valid), .in_sof(fft_sof), .in_re(fft_re), .in_im(fft_im),
    .out_valid(pwr_valid), .out_sof(pwr_sof), .out_power(pwr)
  );

  averager #(.N(N)) u_avg (
    .clk(aclk), .rst(rst),
    .run_log2(run_log2), .busy(busy), .run_start(start),
    .in_valid(pwr_valid), .in_sof(pwr_sof), .in_power(pwr),
    .run_done(run_done), .frames(frames), .peak_bin(peak_bin),
    .rd_bin(rd_bin), .rd_data(rd_data)
  );

  axil_regs #(.N(N)) u_regs (
    .clk(aclk), .aresetn(aresetn),
    .s_axi_awaddr(s_axi_awaddr), .s_axi_awprot(s_axi_awprot),
    .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(s_axi_wstrb),
    .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
    .s_axi_bresp(s_axi_bresp), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(s_axi_bready),
    .s_axi_araddr(s_axi_araddr), .s_axi_arprot(s_axi_arprot),
    .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_rdata(s_axi_rdata), .s_axi_rresp(s_axi_rresp),
    .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(s_axi_rready),
    .rst(rst), .start(start), .avg_log2(avg_log2),
    .busy(busy), .done(done), .overflow_seen(overflow_seen), .gap_seen(gap_seen),
    .frames(frames), .peak_bin(peak_bin),
    .rd_bin(rd_bin), .rd_data(rd_data)
  );

endmodule

`default_nettype wire
