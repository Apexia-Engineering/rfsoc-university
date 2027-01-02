// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// build_info: what is in this bitstream, and are its clocks running?
// RFSoC University, 120 module 14.
//
//   0x00  ID       0x424C4431, "BLD1"
//   0x04  GIT      first 8 hex digits of the commit the build came from
//   0x08  FLAGS    bit 0: the working tree had uncommitted changes
//   0x0C  STAMP    the bitstream's USR_ACCESS word: its time stamp
//   0x10  ADC_KHZ  frequency of adc_clk, measured over the last millisecond
//   0x14  DAC_KHZ  the same for dac_clk
//   0x18  SCRATCH  read and write, does nothing
//
// It runs on a clock from the PS, which is there as soon as the chip is configured. Read
// it first. If ADC_KHZ is 0, a register block on that clock cannot answer, and a
// processor that asks it waits for ever.

`default_nettype none

module build_info #(
  parameter [31:0] GIT_HASH = 32'h00000000,
  parameter integer DIRTY   = 0,
  parameter integer WINDOW  = 100000                 // clocks of aclk in a millisecond
) (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axi, ASSOCIATED_RESET aresetn" *)
  input  wire        aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire        aresetn,

  input  wire [31:0] stamp,                          // from the USR_ACCESSE2 primitive
  input  wire        adc_clk,
  input  wire        dac_clk,

  input  wire [7:0]  s_axi_awaddr,
  input  wire        s_axi_awvalid,
  output wire        s_axi_awready,
  input  wire [31:0] s_axi_wdata,
  input  wire [3:0]  s_axi_wstrb,
  input  wire        s_axi_wvalid,
  output wire        s_axi_wready,
  output wire [1:0]  s_axi_bresp,
  output wire        s_axi_bvalid,
  input  wire        s_axi_bready,
  input  wire [7:0]  s_axi_araddr,
  input  wire        s_axi_arvalid,
  output wire        s_axi_arready,
  output wire [31:0] s_axi_rdata,
  output wire [1:0]  s_axi_rresp,
  output wire        s_axi_rvalid,
  input  wire        s_axi_rready
);

  wire        wr;
  wire [7:0]  wr_addr, rd_addr;
  wire [31:0] wr_data;
  reg  [31:0] rd_data, scratch;
  wire [23:0] adc_khz, dac_khz;

  axil_slave #(.ADDR_WIDTH(8)) u_bus (
    .aclk(aclk), .aresetn(aresetn),
    .s_axi_awaddr(s_axi_awaddr), .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(s_axi_wstrb), .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
    .s_axi_bresp(s_axi_bresp), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(s_axi_bready),
    .s_axi_araddr(s_axi_araddr), .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_rdata(s_axi_rdata), .s_axi_rresp(s_axi_rresp), .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(s_axi_rready),
    .wr(wr), .wr_addr(wr_addr), .wr_data(wr_data), .rd_addr(rd_addr), .rd_data(rd_data)
  );

  clock_meter #(.WINDOW(WINDOW)) u_adc (.clk(aclk), .rst(~aresetn), .meas_clk(adc_clk), .count(adc_khz));
  clock_meter #(.WINDOW(WINDOW)) u_dac (.clk(aclk), .rst(~aresetn), .meas_clk(dac_clk), .count(dac_khz));

  always @(posedge aclk)
    if (~aresetn)                      scratch <= 32'd0;
    else if (wr & (wr_addr == 8'h18))  scratch <= wr_data;

  always @(*)
    case (rd_addr)
      8'h00:   rd_data = 32'h424C4431;
      8'h04:   rd_data = GIT_HASH;
      8'h08:   rd_data = {31'd0, DIRTY != 0};
      8'h0C:   rd_data = stamp;
      8'h10:   rd_data = {8'd0, adc_khz};
      8'h14:   rd_data = {8'd0, dac_khz};
      8'h18:   rd_data = scratch;
      default: rd_data = 32'd0;
    endcase

endmodule

`default_nettype wire
