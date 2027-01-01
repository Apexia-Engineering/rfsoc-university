// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// word_cross: move any word across clocks with a request and an acknowledge.
// RFSoC University, F6 module 9. Given.
//
// The data never passes through a synchronizer. It sits still in held while
// one bit, req, crosses; dst_data is loaded only when req has arrived, and held
// may not change until ack has come back. Two-phase: each flip of req is one
// word, each flip of ack answers it.

module word_cross #(
    parameter int WIDTH = 16,
    parameter int WINDOW_PS = 0
) (
    input  logic             src_clk,
    input  logic             src_valid,
    output logic             src_ready,
    input  logic [WIDTH-1:0] src_data,
    input  logic             dst_clk,
    output logic             dst_valid,  // high for one dst_clk per word
    output logic [WIDTH-1:0] dst_data
);

  logic [WIDTH-1:0] held;
  logic req, ack, req_dst, ack_src;

  initial held = '0;
  initial req = 1'b0;
  initial ack = 1'b0;
  initial dst_valid = 1'b0;
  initial dst_data = '0;

  assign src_ready = (req == ack_src);

  always_ff @(posedge src_clk)
    if (src_valid && src_ready) begin
      held <= src_data;
      req  <= ~req;
    end

  sync_bits #(.WINDOW_PS(WINDOW_PS), .SEED(3)) sync_req (.clk(dst_clk), .d(req), .q(req_dst));
  sync_bits #(.WINDOW_PS(WINDOW_PS), .SEED(5)) sync_ack (.clk(src_clk), .d(ack), .q(ack_src));

  always_ff @(posedge dst_clk) begin
    dst_valid <= (req_dst != ack);
    if (req_dst != ack) begin
      dst_data <= held;
      ack      <= req_dst;
    end
  end

endmodule
