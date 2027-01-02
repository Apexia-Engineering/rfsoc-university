// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Power of every 8th sample. The logic is slow, so it gets 8 clocks: an enable, ce, is high for
// one clock in 8, and the constraints tell Vivado so:
//   set_multicycle_path 8 -setup -to [get_cells p_reg*]
//   set_multicycle_path 7 -hold  -to [get_cells p_reg*]
//
// The constraint is a promise: the inputs of the slow logic hold still for all 8 clocks. So the
// registers that feed it load on ce too, and the answer comes one ce later.

`timescale 1ps/1ps
`default_nettype none

module slow_sqmag #(
  parameter integer DELAY_PS = 0
) (
  input  wire               clk,
  input  wire               rst,
  input  wire signed [15:0] i,            // a new sample every clock
  input  wire signed [15:0] q,
  output reg         [31:0] p,            // the power of one sample in 8
  output reg                p_valid
);
  reg [2:0] count;
  wire      ce = (count == 3'd7);         // one clock in 8

  reg signed [15:0] i_r, q_r;
  wire       [31:0] cloud;
  reg               started;

  sqmag_cloud #(.DELAY_PS(DELAY_PS)) u_cloud (.i(i_r), .q(q_r), .p(cloud));

  always @(posedge clk) begin
    count   <= rst ? 3'd0 : count + 3'd1;
    p_valid <= ce && !rst && started;
    if (rst)     started <= 1'b0;
    else if (ce) started <= 1'b1;         // the first ce only loads; there is no answer yet
    if (ce) begin
      i_r <= i;
      q_r <= q;
    end
    if (ce) p <= cloud;
  end
endmodule

`default_nettype wire
