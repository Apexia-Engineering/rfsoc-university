// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The module 12 puzzle: the lab's dac_player with a three-word loop. Word k of the RAM holds k + 1.
`default_nettype none
module player3 (
  input  wire       clk, rst, enable,
  output wire [1:0] addr,
  output wire [3:0] tdata,
  output wire       loop_start
);
  wire playing, ram_en, tvalid;
  reg [3:0] word, data;
  always @(posedge clk) begin
    word <= {2'b00, addr} + 4'd1;
    data <= word;
  end
  dac_player #(.WIDTH(4), .ADDR_WIDTH(2), .READ_LATENCY(2)) dut (
    .aclk(clk), .aresetn(~rst), .enable(enable), .last(2'd2), .playing(playing), .loop_start(loop_start),
    .ram_en(ram_en), .ram_addr(addr), .ram_data(data),
    .m_axis_tdata(tdata), .m_axis_tvalid(tvalid), .m_axis_tready(1'b1));
endmodule
`default_nettype wire
