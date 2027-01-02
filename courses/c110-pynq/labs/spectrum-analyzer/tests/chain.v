// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The analyzer's data path as spectrum.tcl wires it: the RF-ADC's two streams, iq_join, the core.
// The low half of s_axis_tdata is the converter's m22 stream (I), the high half is m23 (Q).
// SWAP = 1 crosses them, to show that the test can tell.

`default_nettype none

module chain #(
  parameter integer N    = 64,
  parameter integer SWAP = 0
) (
  input  wire        aclk,
  input  wire        aresetn,
  input  wire [31:0] s_axis_tdata,
  input  wire        s_axis_tvalid,
  output wire        s_axis_tready,
  input  wire        overflow_in,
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
  output wire        irq
);

  wire [15:0] m22 = s_axis_tdata[15:0];
  wire [15:0] m23 = s_axis_tdata[31:16];
  wire [31:0] iq;
  wire        iq_valid, iq_ready, i_ready, q_ready;

  assign s_axis_tready = i_ready & q_ready;

  iq_join u_join (
    .aclk(aclk), .aresetn(aresetn),
    .s_axis_i_tdata(SWAP != 0 ? m23 : m22), .s_axis_i_tvalid(s_axis_tvalid), .s_axis_i_tready(i_ready),
    .s_axis_q_tdata(SWAP != 0 ? m22 : m23), .s_axis_q_tvalid(s_axis_tvalid), .s_axis_q_tready(q_ready),
    .m0_axis_tdata(), .m0_axis_tvalid(), .m0_axis_tready(1'b1),
    .m1_axis_tdata(iq), .m1_axis_tvalid(iq_valid), .m1_axis_tready(iq_ready)
  );

  spectrum_core #(.N(N)) u_core (
    .aclk(aclk), .aresetn(aresetn),
    .s_axis_tdata(iq), .s_axis_tvalid(iq_valid), .s_axis_tready(iq_ready),
    .overflow_in(overflow_in),
    .s_axi_awaddr(s_axi_awaddr), .s_axi_awprot(s_axi_awprot),
    .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(s_axi_wstrb),
    .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
    .s_axi_bresp(s_axi_bresp), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(s_axi_bready),
    .s_axi_araddr(s_axi_araddr), .s_axi_arprot(s_axi_arprot),
    .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_rdata(s_axi_rdata), .s_axi_rresp(s_axi_rresp),
    .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(s_axi_rready),
    .irq(irq)
  );

endmodule

`default_nettype wire
