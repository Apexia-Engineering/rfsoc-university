// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axil_slave: the AXI4-Lite handshakes, so that a register block holds only registers.
// RFSoC University, 120 module 14. Given.
//
//   write   wr is high for one clock with wr_addr and wr_data. Whole 32-bit words only
//   read    put the register for rd_addr on rd_data, from a plain case statement
//
// One write and one read at a time. Every address answers OKAY.

`default_nettype none

module axil_slave #(
  parameter integer ADDR_WIDTH = 8
) (
  input  wire                  aclk,
  input  wire                  aresetn,

  input  wire [ADDR_WIDTH-1:0] s_axi_awaddr,
  input  wire                  s_axi_awvalid,
  output wire                  s_axi_awready,
  input  wire [31:0]           s_axi_wdata,
  input  wire [3:0]            s_axi_wstrb,
  input  wire                  s_axi_wvalid,
  output wire                  s_axi_wready,
  output wire [1:0]            s_axi_bresp,
  output reg                   s_axi_bvalid,
  input  wire                  s_axi_bready,
  input  wire [ADDR_WIDTH-1:0] s_axi_araddr,
  input  wire                  s_axi_arvalid,
  output wire                  s_axi_arready,
  output reg  [31:0]           s_axi_rdata,
  output wire [1:0]            s_axi_rresp,
  output reg                   s_axi_rvalid,
  input  wire                  s_axi_rready,

  output reg                   wr,
  output reg  [ADDR_WIDTH-1:0] wr_addr,
  output reg  [31:0]           wr_data,
  output reg  [ADDR_WIDTH-1:0] rd_addr,
  input  wire [31:0]           rd_data
);

  // The address and the data of a write may come in either order: take them together.
  wire take_write = s_axi_awvalid & s_axi_wvalid & ~s_axi_bvalid & ~wr;
  reg  reading;

  assign s_axi_awready = take_write;
  assign s_axi_wready  = take_write;
  assign s_axi_arready = ~reading & ~s_axi_rvalid;
  assign s_axi_bresp   = 2'b00;
  assign s_axi_rresp   = 2'b00;

  always @(posedge aclk) begin
    wr <= take_write & (&s_axi_wstrb);
    if (take_write) begin
      wr_addr      <= {s_axi_awaddr[ADDR_WIDTH-1:2], 2'b00};
      wr_data      <= s_axi_wdata;
      s_axi_bvalid <= 1'b1;
    end else if (s_axi_bready) begin
      s_axi_bvalid <= 1'b0;
    end

    reading <= s_axi_arvalid & s_axi_arready;
    if (s_axi_arvalid & s_axi_arready) rd_addr <= {s_axi_araddr[ADDR_WIDTH-1:2], 2'b00};
    if (reading) begin
      s_axi_rdata  <= rd_data;
      s_axi_rvalid <= 1'b1;
    end else if (s_axi_rready) begin
      s_axi_rvalid <= 1'b0;
    end

    if (~aresetn) begin
      wr           <= 1'b0;
      s_axi_bvalid <= 1'b0;
      reading      <= 1'b0;
      s_axi_rvalid <= 1'b0;
    end
  end

  wire unused = &{1'b0, s_axi_awaddr[1:0], s_axi_araddr[1:0]};

endmodule

`default_nettype wire
