// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iq_select: the four 16-bit streams of ADC tile 226 as one stream of complex samples.
// RFSoC University, 120 module 15.
//
// A dual RF-ADC tile sends I and Q on two streams, side by side:
//   ADC_A, the upper converter (vin2_23):  I on m22_axis, Q on m23_axis
//   ADC_B, the lower converter (vin2_01):  I on m20_axis, Q on m21_axis
//
// Out comes {Q, I}, I in bits 15:0, registered, so nothing later can slip I against Q.
// m_axis_tready is not looked at: the converter would not slow down for it.

`default_nettype none

module iq_select (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis_a_i:s_axis_a_q:s_axis_b_i:s_axis_b_q, ASSOCIATED_RESET aresetn" *)
  input  wire        aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire        aresetn,
  input  wire        pick_b,             // 0: ADC_A   1: ADC_B

  input  wire [15:0] s_axis_a_i_tdata,
  input  wire        s_axis_a_i_tvalid,
  output wire        s_axis_a_i_tready,
  input  wire [15:0] s_axis_a_q_tdata,
  input  wire        s_axis_a_q_tvalid,
  output wire        s_axis_a_q_tready,
  input  wire [15:0] s_axis_b_i_tdata,
  input  wire        s_axis_b_i_tvalid,
  output wire        s_axis_b_i_tready,
  input  wire [15:0] s_axis_b_q_tdata,
  input  wire        s_axis_b_q_tvalid,
  output wire        s_axis_b_q_tready,

  output reg  [31:0] iq,
  output reg         iq_valid
);

  assign s_axis_a_i_tready = 1'b1;
  assign s_axis_a_q_tready = 1'b1;
  assign s_axis_b_i_tready = 1'b1;
  assign s_axis_b_q_tready = 1'b1;

  always @(posedge aclk) begin
    iq       <= pick_b ? {s_axis_b_q_tdata, s_axis_b_i_tdata} : {s_axis_a_q_tdata, s_axis_a_i_tdata};
    iq_valid <= aresetn & (pick_b ? (s_axis_b_i_tvalid & s_axis_b_q_tvalid)
                                  : (s_axis_a_i_tvalid & s_axis_a_q_tvalid));
  end

endmodule

`default_nettype wire
