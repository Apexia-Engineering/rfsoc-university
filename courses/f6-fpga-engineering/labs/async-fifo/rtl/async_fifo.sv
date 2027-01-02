// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// async_fifo: words in on wclk, the same words out on rclk, in order.
// RFSoC University, F6 module 9. Your job.
//
// This starter passes an ordinary simulation. It sends binary pointers across, so
// it fails as soon as capture is random. Change what is marked 1 and 2.
//
// rdata shows the oldest word whenever rempty is low; ren takes it. Writes while
// wfull and reads while rempty are ignored. Each side resets on its own clock;
// hold both resets together for a few cycles of the slower clock.

module async_fifo #(
    parameter int WIDTH = 16,
    parameter int ADDR_BITS = 4,  // depth is 2 to this power
    parameter int STAGES = 2,
    parameter int WINDOW_PS = 0,  // simulation only: see meta_ff in cdc-inject
    parameter int SKEW_PS = 0     // simulation only: see skewed_bus in cdc-inject
) (
    input  logic             wclk,
    input  logic             wrst,
    input  logic             wen,
    input  logic [WIDTH-1:0] wdata,
    output logic             wfull,
    input  logic             rclk,
    input  logic             rrst,
    input  logic             ren,
    output logic [WIDTH-1:0] rdata,
    output logic             rempty
);

  typedef logic [ADDR_BITS:0] ptr_t;  // one bit more than the address, to tell full from empty

  function automatic ptr_t to_gray(input ptr_t b);
    return b;  // 1. Gray-code it
  endfunction

  logic [WIDTH-1:0] mem[2**ADDR_BITS];
  ptr_t wbin, wbin_next, wgray, wgray_rclk;
  ptr_t rbin, rbin_next, rgray, rgray_wclk;

  // ---------------------------------------------------------------- write side
  assign wbin_next = wbin + ptr_t'(wen && !wfull);

  always_ff @(posedge wclk) begin
    if (wen && !wfull) mem[wbin[ADDR_BITS-1:0]] <= wdata;
    if (wrst) begin
      wbin  <= '0;
      wgray <= '0;
      wfull <= 1'b0;
    end else begin
      wbin  <= wbin_next;
      wgray <= to_gray(wbin_next);
      // Full: the write pointer is a whole memory ahead. In binary that is the read
      // pointer with its top bit inverted. 2. What is it in Gray code?
      wfull <= to_gray(wbin_next) == (rgray_wclk ^ (ptr_t'(1) << ADDR_BITS));
    end
  end

  // ----------------------------------------------------------------- read side
  assign rbin_next = rbin + ptr_t'(ren && !rempty);
  assign rdata = mem[rbin[ADDR_BITS-1:0]];

  always_ff @(posedge rclk)
    if (rrst) begin
      rbin   <= '0;
      rgray  <= '0;
      rempty <= 1'b1;
    end else begin
      rbin   <= rbin_next;
      rgray  <= to_gray(rbin_next);
      rempty <= to_gray(rbin_next) == wgray_rclk;
    end

  // ------------------------------------------------- the only crossings: two pointers
  ptr_t wgray_wire, rgray_wire;  // the same pointers after the routing between the clocks

  skewed_bus #(.WIDTH(ADDR_BITS + 1), .SKEW_PS(SKEW_PS)) wires_w2r (.d(wgray), .q(wgray_wire));
  skewed_bus #(.WIDTH(ADDR_BITS + 1), .SKEW_PS(SKEW_PS)) wires_r2w (.d(rgray), .q(rgray_wire));

  sync_bits #(
      .WIDTH(ADDR_BITS + 1), .STAGES(STAGES), .WINDOW_PS(WINDOW_PS), .SEED(11)
  ) sync_w2r (.clk(rclk), .d(wgray_wire), .q(wgray_rclk));
  sync_bits #(
      .WIDTH(ADDR_BITS + 1), .STAGES(STAGES), .WINDOW_PS(WINDOW_PS), .SEED(13)
  ) sync_r2w (.clk(wclk), .d(rgray_wire), .q(rgray_wclk));

endmodule
