// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The module 11 puzzle: the lab's axis_capture, set to 3 beats and waiting for a trigger.
`default_nettype none
module capture3 (
  input  wire       clk, rst, arm, trig, tready,
  input  wire [7:0] din,
  output wire       tvalid, tlast, overflow,
  output wire [7:0] tdata
);
  wire busy, done, gap, ready_in;
  axis_capture #(.WIDTH(8)) dut (
    .aclk(clk), .aresetn(~rst), .arm(arm), .trig_en(1'b1), .trig(trig), .beats(24'd3),
    .busy(busy), .done(done), .overflow(overflow), .gap(gap),
    .s_axis_tdata(din), .s_axis_tvalid(1'b1), .s_axis_tready(ready_in),
    .m_axis_tdata(tdata), .m_axis_tvalid(tvalid), .m_axis_tlast(tlast), .m_axis_tready(tready));
endmodule
`default_nettype wire
