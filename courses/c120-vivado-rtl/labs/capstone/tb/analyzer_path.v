// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// analyzer_path: iq_select and the shared spectrum_core, connected as the block design
// connects them. RFSoC University, 120 module 15. Only the simulation uses this file.

`default_nettype none

module analyzer_path (
  input  wire        aclk,
  input  wire        aresetn,
  input  wire        pick_b,
  input  wire [15:0] a_i, a_q, b_i, b_q,
  input  wire        adc_valid,
  input  wire [15:0] s_axi_awaddr,
  input  wire        s_axi_awvalid,
  output wire        s_axi_awready,
  input  wire [31:0] s_axi_wdata,
  input  wire        s_axi_wvalid,
  output wire        s_axi_wready,
  output wire        s_axi_bvalid,
  input  wire [15:0] s_axi_araddr,
  input  wire        s_axi_arvalid,
  output wire        s_axi_arready,
  output wire [31:0] s_axi_rdata,
  output wire        s_axi_rvalid,
  output wire        irq
);

  wire [31:0] iq;
  wire        iq_valid;

  iq_select u_select (
    .aclk(aclk), .aresetn(aresetn), .pick_b(pick_b),
    .s_axis_a_i_tdata(a_i), .s_axis_a_i_tvalid(adc_valid), .s_axis_a_i_tready(),
    .s_axis_a_q_tdata(a_q), .s_axis_a_q_tvalid(adc_valid), .s_axis_a_q_tready(),
    .s_axis_b_i_tdata(b_i), .s_axis_b_i_tvalid(adc_valid), .s_axis_b_i_tready(),
    .s_axis_b_q_tdata(b_q), .s_axis_b_q_tvalid(adc_valid), .s_axis_b_q_tready(),
    .iq(iq), .iq_valid(iq_valid)
  );

  spectrum_core #(.N(4096)) u_core (
    .aclk(aclk), .aresetn(aresetn),
    .s_axis_tdata(iq), .s_axis_tvalid(iq_valid), .s_axis_tready(),
    .overflow_in(1'b0),
    .s_axi_awaddr(s_axi_awaddr), .s_axi_awprot(3'b000), .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(4'hF), .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
    .s_axi_bresp(), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(1'b1),
    .s_axi_araddr(s_axi_araddr), .s_axi_arprot(3'b000), .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_rdata(s_axi_rdata), .s_axi_rresp(), .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(1'b1),
    .irq(irq)
  );

endmodule

`default_nettype wire
