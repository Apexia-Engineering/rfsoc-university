// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fifo_async: a queue of 2 ** ADDR_WIDTH words between two unrelated clocks, first word falls through.
// RFSoC University, F7 module 7. Given: read it beside the lesson.
//
// Each side needs to see the other side's pointer. A binary pointer can change many bits at once, and
// a synchronizer that catches it in the middle of a change can return a value that never existed. In
// Gray code one bit changes per step, so the worst case is a pointer that is one step old. An old
// pointer makes the queue look fuller to the writer and emptier to the reader than it is: both safe.

module fifo_async #(
    parameter int WIDTH      = 32,
    parameter int ADDR_WIDTH = 5
) (
    input  logic             wr_clk,
    input  logic             wr_en,
    input  logic [WIDTH-1:0] din,
    output logic             full,
    input  logic             rd_clk,
    input  logic             rd_en,
    output logic [WIDTH-1:0] dout,
    output logic             empty
);

  logic [WIDTH-1:0] mem[2**ADDR_WIDTH];

  logic [ADDR_WIDTH:0] wbin = '0, wgray = '0;  // write pointer, on wr_clk
  logic [ADDR_WIDTH:0] rbin = '0, rgray = '0;  // read pointer, on rd_clk
  (* ASYNC_REG = "TRUE" *) logic [ADDR_WIDTH:0] rgray_w1 = '0, rgray_w2 = '0;  // rgray seen by wr_clk
  (* ASYNC_REG = "TRUE" *) logic [ADDR_WIDTH:0] wgray_r1 = '0, wgray_r2 = '0;  // wgray seen by rd_clk

  // ---- write side
  wire                do_write = wr_en && !full;
  wire [ADDR_WIDTH:0] wbin_next = wbin + {{ADDR_WIDTH{1'b0}}, do_write};

  always_ff @(posedge wr_clk) begin
    if (do_write) mem[wbin[ADDR_WIDTH-1:0]] <= din;
    wbin                 <= wbin_next;
    wgray                <= wbin_next ^ (wbin_next >> 1);
    {rgray_w2, rgray_w1} <= {rgray_w1, rgray};
  end

  // Full when the write pointer is a whole lap ahead. In Gray code that is: top two bits differ.
  assign full = (wgray == {~rgray_w2[ADDR_WIDTH:ADDR_WIDTH-1], rgray_w2[ADDR_WIDTH-2:0]});

  // ---- read side
  wire                do_read = rd_en && !empty;
  wire [ADDR_WIDTH:0] rbin_next = rbin + {{ADDR_WIDTH{1'b0}}, do_read};

  always_ff @(posedge rd_clk) begin
    rbin                 <= rbin_next;
    rgray                <= rbin_next ^ (rbin_next >> 1);
    {wgray_r2, wgray_r1} <= {wgray_r1, wgray};
  end

  assign empty = (rgray == wgray_r2);
  assign dout  = mem[rbin[ADDR_WIDTH-1:0]];

endmodule
