// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// rf_ctrl: the registers of the capture path and the waveform player.
// RFSoC University, 120 modules 11 to 15.
//
//   0x00  ID          0x52464354, "RFCT"
//   0x04  CONTROL     bit 0 play, bit 1 pick ADC_B, bit 2 start captures with the waveform loop
//   0x08  PLAY_LAST   index of the waveform's last word
//   0x0C  CAP_BEATS   samples in a capture
//   0x10  CAP_ARM     write 1: arm one capture. Reads 0
//   0x14  CAP_STATUS  bit 0 busy, 1 done, 2 overflow, 3 gap
//
// It runs on the converter's own clock, so none of these bits crosses a clock. The bus
// does, in the SmartConnect in front of it. The price: no converter clock, no answer.
// Read build_info first.

`default_nettype none

module rf_ctrl (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axi, ASSOCIATED_RESET aresetn" *)
  input  wire        aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire        aresetn,

  output wire        play,
  output wire        pick_b,
  output wire        trig_en,
  output reg  [13:0] play_last,
  output reg  [23:0] cap_beats,
  output reg         cap_arm,
  input  wire        cap_busy,
  input  wire        cap_done,
  input  wire        cap_overflow,
  input  wire        cap_gap,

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
  reg  [31:0] rd_data;
  reg  [2:0]  control;

  assign {trig_en, pick_b, play} = control;

  axil_slave #(.ADDR_WIDTH(8)) u_bus (
    .aclk(aclk), .aresetn(aresetn),
    .s_axi_awaddr(s_axi_awaddr), .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
    .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(s_axi_wstrb), .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
    .s_axi_bresp(s_axi_bresp), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(s_axi_bready),
    .s_axi_araddr(s_axi_araddr), .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
    .s_axi_rdata(s_axi_rdata), .s_axi_rresp(s_axi_rresp), .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(s_axi_rready),
    .wr(wr), .wr_addr(wr_addr), .wr_data(wr_data), .rd_addr(rd_addr), .rd_data(rd_data)
  );

  always @(posedge aclk) begin
    cap_arm <= wr & (wr_addr == 8'h10) & wr_data[0];
    if (wr)
      case (wr_addr)
        8'h04:   control   <= wr_data[2:0];
        8'h08:   play_last <= wr_data[13:0];
        8'h0C:   cap_beats <= wr_data[23:0];
        default: ;
      endcase
    if (~aresetn) begin
      control   <= 3'd0;
      play_last <= 14'd0;
      cap_beats <= 24'd0;
      cap_arm   <= 1'b0;
    end
  end

  always @(*)
    case (rd_addr)
      8'h00:   rd_data = 32'h52464354;
      8'h04:   rd_data = {29'd0, control};
      8'h08:   rd_data = {18'd0, play_last};
      8'h0C:   rd_data = {8'd0, cap_beats};
      8'h14:   rd_data = {28'd0, cap_gap, cap_overflow, cap_done, cap_busy};
      default: rd_data = 32'd0;
    endcase

  wire unused = &{1'b0, wr_data[31:24]};

endmodule

`default_nettype wire
