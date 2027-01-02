// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// energy: the kernel of 140 module 1 as RTL. Written by hand with the ports and the handshake
// Vitis HLS gives such a function by default. It is not the tool's output.
//
// One iteration, as in the schedule of module 2:
//   clock 0  address out      clock 1, 2  multiply      clock 3  add
// BUG picks a mistake to plant, for the exercise of module 7:
//   0  none    1  the sum has 40 bits    2  the last sample is left out    3  the sum is never cleared
module energy #(
    parameter BUG = 0
) (
    input  wire               ap_clk,
    input  wire               ap_rst,
    input  wire               ap_start,
    output wire               ap_done,
    output wire               ap_idle,
    output wire               ap_ready,
    output wire        [ 9:0] i_in_address0,
    output wire               i_in_ce0,
    input  wire signed [15:0] i_in_q0,
    output wire        [ 9:0] q_in_address0,
    output wire               q_in_ce0,
    input  wire signed [15:0] q_in_q0,
    output wire        [41:0] ap_return
);
  localparam IDLE = 2'd0, LOOP = 2'd1, FLUSH = 2'd2, DONE = 2'd3;
  localparam [9:0] LAST = (BUG == 2) ? 10'd1022 : 10'd1023;

  reg [1:0] state;
  reg [9:0] n;
  reg v1, v2, v3;                          // the sample of clock 1, 2 and 3 is a real one
  reg signed [15:0] i_r, q_r;
  reg [30:0] i_sq, q_sq;                   // up to 2^30
  reg [41:0] sum;

  wire signed [30:0] i_mul = i_r * i_r;    // a square is never negative: read it as unsigned
  wire signed [30:0] q_mul = q_r * q_r;
  wire [41:0] next = sum + {11'd0, i_sq} + {11'd0, q_sq};

  always @(posedge ap_clk) begin
    if (ap_rst) begin
      state <= IDLE;
      v1 <= 1'b0;
      v2 <= 1'b0;
      v3 <= 1'b0;
      sum <= 42'd0;
    end else begin
      case (state)
        IDLE:
        if (ap_start) begin
          state <= LOOP;
          n <= 10'd0;
          if (BUG != 3) sum <= 42'd0;
        end
        LOOP: begin
          n <= n + 10'd1;
          if (n == LAST) state <= FLUSH;
        end
        FLUSH: if (!v1 && !v2) state <= DONE;  // the last product is being added now
        default: state <= IDLE;
      endcase
      v1 <= (state == LOOP);
      v2 <= v1;
      v3 <= v2;
      if (v3) sum <= (BUG == 1) ? {2'd0, next[39:0]} : next;
    end
    i_r  <= i_in_q0;
    q_r  <= q_in_q0;
    i_sq <= i_mul;
    q_sq <= q_mul;
  end

  assign i_in_address0 = n;
  assign q_in_address0 = n;
  assign i_in_ce0 = (state == LOOP);
  assign q_in_ce0 = (state == LOOP);
  assign ap_idle = (state == IDLE) && !ap_start;
  assign ap_done = (state == DONE);
  assign ap_ready = ap_done;
  assign ap_return = sum;
endmodule
