// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// axis_fifo: an AXI4-Stream FIFO between two unrelated clocks, 2^ADDR_WIDTH beats deep.
// RFSoC University, 120 module 11. Given: it stands in for AMD's AXI4-Stream Data FIFO
// so that the whole path simulates in open tools. In Vivado use AMD's: it carries its own
// timing constraints, and this one has none.
//
// The pointers cross in Gray code, one changing bit per step, so the worst a
// synchronizer can see is a pointer that is one step old.

`default_nettype none

module axis_fifo #(
  parameter integer WIDTH      = 32,
  parameter integer ADDR_WIDTH = 5
) (
  input  wire             s_aclk,
  input  wire [WIDTH-1:0] s_axis_tdata,
  input  wire             s_axis_tlast,
  input  wire             s_axis_tvalid,
  output wire             s_axis_tready,

  input  wire             m_aclk,
  output wire [WIDTH-1:0] m_axis_tdata,
  output wire             m_axis_tlast,
  output wire             m_axis_tvalid,
  input  wire             m_axis_tready
);

  reg [WIDTH:0] mem [0:(1 << ADDR_WIDTH)-1];

  reg [ADDR_WIDTH:0] wbin = 0, wgray = 0, rbin = 0, rgray = 0;
  (* ASYNC_REG = "TRUE" *) reg [ADDR_WIDTH:0] rgray_s1 = 0, rgray_s2 = 0;
  (* ASYNC_REG = "TRUE" *) reg [ADDR_WIDTH:0] wgray_m1 = 0, wgray_m2 = 0;

  wire                push      = s_axis_tvalid & s_axis_tready;
  wire                pop       = m_axis_tvalid & m_axis_tready;
  wire [ADDR_WIDTH:0] wbin_next = wbin + {{ADDR_WIDTH{1'b0}}, push};
  wire [ADDR_WIDTH:0] rbin_next = rbin + {{ADDR_WIDTH{1'b0}}, pop};

  // Full when the write pointer is one whole lap ahead: in Gray code, the top two bits differ.
  assign s_axis_tready = (wgray != {~rgray_s2[ADDR_WIDTH:ADDR_WIDTH-1], rgray_s2[ADDR_WIDTH-2:0]});
  assign m_axis_tvalid = (rgray != wgray_m2);
  assign {m_axis_tlast, m_axis_tdata} = mem[rbin[ADDR_WIDTH-1:0]];

  always @(posedge s_aclk) begin
    if (push) mem[wbin[ADDR_WIDTH-1:0]] <= {s_axis_tlast, s_axis_tdata};
    wbin     <= wbin_next;
    wgray    <= wbin_next ^ (wbin_next >> 1);
    rgray_s1 <= rgray;
    rgray_s2 <= rgray_s1;
  end

  always @(posedge m_aclk) begin
    rbin     <= rbin_next;
    rgray    <= rbin_next ^ (rbin_next >> 1);
    wgray_m1 <= wgray;
    wgray_m2 <= wgray_m1;
  end

endmodule

`default_nettype wire
