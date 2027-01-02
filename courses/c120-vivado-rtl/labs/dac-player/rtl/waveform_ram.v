// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// waveform_ram: 2^ADDR_WIDTH words of 32 bits with two clocks.
// RFSoC University, 120 module 12. Given.
//
//   port A   the processor, through AMD's AXI BRAM Controller: byte addresses, byte enables,
//            read data one clock after the address
//   port B   the player: word addresses, read only, data two clocks after the address,
//            because the block RAM's output register is in use

`default_nettype none

module waveform_ram #(
  parameter integer ADDR_WIDTH = 14
) (
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A CLK" *)
  (* X_INTERFACE_PARAMETER = "MASTER_TYPE BRAM_CTRL, READ_WRITE_MODE READ_WRITE" *)
  input  wire                  a_clk,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A RST" *)
  input  wire                  a_rst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A EN" *)
  input  wire                  a_en,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A WE" *)
  input  wire [3:0]            a_we,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A ADDR" *)
  input  wire [ADDR_WIDTH+1:0] a_addr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A DIN" *)
  input  wire [31:0]           a_din,
  (* X_INTERFACE_INFO = "xilinx.com:interface:bram:1.0 BRAM_A DOUT" *)
  output reg  [31:0]           a_dout,

  input  wire                  b_clk,
  input  wire                  b_en,
  input  wire [ADDR_WIDTH-1:0] b_addr,
  output reg  [31:0]           b_data
);

  (* ram_style = "block" *) reg [31:0] mem [0:(1 << ADDR_WIDTH)-1];
  reg [31:0] b_word;

  integer k;
  initial for (k = 0; k < (1 << ADDR_WIDTH); k = k + 1) mem[k] = 32'd0;

  always @(posedge a_clk) begin
    if (a_en) begin
      for (k = 0; k < 4; k = k + 1)
        if (a_we[k]) mem[a_addr[ADDR_WIDTH+1:2]][8*k +: 8] <= a_din[8*k +: 8];
      a_dout <= mem[a_addr[ADDR_WIDTH+1:2]];
    end
  end

  always @(posedge b_clk) begin
    if (b_en) b_word <= mem[b_addr];
    b_data <= b_word;
  end

  wire unused = &{1'b0, a_rst, a_addr[1:0]};

endmodule

`default_nettype wire
