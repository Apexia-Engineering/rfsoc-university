// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Cuts a packet of BEATS beats out of a stream that never stops, on a rising edge of start.
module packetizer #(
    parameter BEATS = 3
) (
    input  wire clk,
    input  wire rst,
    input  wire start,
    input  wire valid,
    output wire tvalid,
    output wire tlast
);

  localparam [7:0] COUNT = BEATS[7:0];

  reg       start_d;
  reg [7:0] left;

  assign tvalid = valid && (left != 8'd0);
  assign tlast  = tvalid && (left == 8'd1);

  always @(posedge clk) begin
    if (rst) begin
      start_d <= 1'b0;
      left    <= 8'd0;
    end else begin
      start_d <= start;
      if (left == 8'd0) begin
        if (start && !start_d) left <= COUNT;
      end else if (valid) begin
        left <= left - 8'd1;
      end
    end
  end

endmodule
