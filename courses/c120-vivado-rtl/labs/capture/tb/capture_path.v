// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// capture_path: axis_capture on the converter's clock, then a FIFO to the memory side's clock.
// RFSoC University, 120 module 11. Given: the test bench plays the RF-ADC on one end and
// an AXI DMA on the other.

`default_nettype none

module capture_path #(
  parameter integer WIDTH      = 32,
  parameter integer ADDR_WIDTH = 5
) (
  input  wire             adc_aclk,
  input  wire             adc_aresetn,
  input  wire             arm,
  input  wire             trig_en,
  input  wire             trig,
  input  wire [23:0]      beats,
  output wire             busy,
  output wire             done,
  output wire             overflow,
  output wire             gap,
  input  wire [WIDTH-1:0] s_axis_tdata,
  input  wire             s_axis_tvalid,

  input  wire             mem_aclk,
  output wire [WIDTH-1:0] m_axis_tdata,
  output wire             m_axis_tvalid,
  output wire             m_axis_tlast,
  input  wire             m_axis_tready
);

  wire [WIDTH-1:0] cap_tdata;
  wire             cap_tvalid, cap_tlast, cap_tready;
  wire             always_ready;         // the RF-ADC does not look at it, so nobody does

  axis_capture #(.WIDTH(WIDTH)) u_capture (
    .aclk(adc_aclk), .aresetn(adc_aresetn),
    .arm(arm), .trig_en(trig_en), .trig(trig), .beats(beats),
    .busy(busy), .done(done), .overflow(overflow), .gap(gap),
    .s_axis_tdata(s_axis_tdata), .s_axis_tvalid(s_axis_tvalid), .s_axis_tready(always_ready),
    .m_axis_tdata(cap_tdata), .m_axis_tvalid(cap_tvalid), .m_axis_tlast(cap_tlast),
    .m_axis_tready(cap_tready)
  );

  axis_fifo #(.WIDTH(WIDTH), .ADDR_WIDTH(ADDR_WIDTH)) u_fifo (
    .s_aclk(adc_aclk),
    .s_axis_tdata(cap_tdata), .s_axis_tlast(cap_tlast),
    .s_axis_tvalid(cap_tvalid), .s_axis_tready(cap_tready),
    .m_aclk(mem_aclk),
    .m_axis_tdata(m_axis_tdata), .m_axis_tlast(m_axis_tlast),
    .m_axis_tvalid(m_axis_tvalid), .m_axis_tready(m_axis_tready)
  );

  wire unused = always_ready;

endmodule

`default_nettype wire
