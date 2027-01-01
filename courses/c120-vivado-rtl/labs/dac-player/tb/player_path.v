// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// player_path: dac_player and its waveform_ram, as the block design connects them.
// RFSoC University, 120 module 12. Given, for the tests.

`default_nettype none

module player_path #(
  parameter integer ADDR_WIDTH = 6
) (
  input  wire                  aclk,
  input  wire                  aresetn,
  input  wire                  enable,
  input  wire [ADDR_WIDTH-1:0] last,
  output wire                  playing,
  output wire                  loop_start,
  input  wire                  a_clk,
  input  wire                  a_en,
  input  wire [3:0]            a_we,
  input  wire [ADDR_WIDTH+1:0] a_addr,
  input  wire [31:0]           a_din,
  output wire [31:0]           a_dout,
  output wire [31:0]           m_axis_tdata,
  output wire                  m_axis_tvalid,
  input  wire                  m_axis_tready
);

  wire                  ram_en;
  wire [ADDR_WIDTH-1:0] ram_addr;
  wire [31:0]           ram_data;

  waveform_ram #(.ADDR_WIDTH(ADDR_WIDTH)) u_ram (
    .a_clk(a_clk), .a_rst(1'b0), .a_en(a_en), .a_we(a_we), .a_addr(a_addr), .a_din(a_din), .a_dout(a_dout),
    .b_clk(aclk), .b_en(ram_en), .b_addr(ram_addr), .b_data(ram_data)
  );

  dac_player #(.WIDTH(32), .ADDR_WIDTH(ADDR_WIDTH), .READ_LATENCY(2)) u_player (
    .aclk(aclk), .aresetn(aresetn), .enable(enable), .last(last), .playing(playing), .loop_start(loop_start),
    .ram_en(ram_en), .ram_addr(ram_addr), .ram_data(ram_data),
    .m_axis_tdata(m_axis_tdata), .m_axis_tvalid(m_axis_tvalid), .m_axis_tready(m_axis_tready)
  );

endmodule

`default_nettype wire
