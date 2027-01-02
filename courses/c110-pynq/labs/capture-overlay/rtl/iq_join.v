// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// iq_join: the RF-ADC's two 16-bit streams, I and Q, as one 32-bit stream {Q, I}.
//
// A dual RF-ADC tile sends I on an even-numbered stream and Q on the odd one next
// to it. Joining them in the first clock means nothing later can slip one against
// the other. Two copies come out: one for the capture path, one for a second user.
//
// The RF-ADC ignores TREADY, so this module never lowers it and never looks at it.
// Whatever follows must take a sample on every clock.

`default_nettype none

module iq_join (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis_i:s_axis_q:m0_axis:m1_axis, ASSOCIATED_RESET aresetn" *)
  input  wire        aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire        aresetn,

  input  wire [15:0] s_axis_i_tdata,
  input  wire        s_axis_i_tvalid,
  output wire        s_axis_i_tready,

  input  wire [15:0] s_axis_q_tdata,
  input  wire        s_axis_q_tvalid,
  output wire        s_axis_q_tready,

  output reg  [31:0] m0_axis_tdata,
  output reg         m0_axis_tvalid,
  input  wire        m0_axis_tready,

  output wire [31:0] m1_axis_tdata,
  output wire        m1_axis_tvalid,
  input  wire        m1_axis_tready
);

  assign s_axis_i_tready = 1'b1;
  assign s_axis_q_tready = 1'b1;

  always @(posedge aclk) begin
    m0_axis_tdata  <= {s_axis_q_tdata, s_axis_i_tdata};
    m0_axis_tvalid <= aresetn & s_axis_i_tvalid & s_axis_q_tvalid;
  end

  assign m1_axis_tdata  = m0_axis_tdata;
  assign m1_axis_tvalid = m0_axis_tvalid;

  wire unused_ok = &{1'b0, m0_axis_tready, m1_axis_tready};

endmodule

`default_nettype wire
