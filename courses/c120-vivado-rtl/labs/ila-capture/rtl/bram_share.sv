// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The logic of module 3 with an ILA on the worker. One instance is new, and it runs on the same
// clock as everything it watches.
//   ctrl   bit 0  start: a run begins when this goes from 0 to 1
//   status bit 0  busy,  bit 1  done,  bits 31:16  clocks the last run took
module bram_share (
    input  logic        clk,
    input  logic        resetn,
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic [31:0] ctrl,
    /* verilator lint_on UNUSEDSIGNAL */
    output logic [31:0] status,
    input  logic        bram_en,
    input  logic [3:0]  bram_we,
    input  logic [12:0] bram_addr,
    input  logic [31:0] bram_wdata,
    output logic [31:0] bram_rdata
);

  logic        busy, done, wr_en;
  logic [15:0] cycles;
  logic [9:0]  rd_addr, wr_addr;
  logic [31:0] rd_data, wr_data;

  ila_worker watch (  // build.tcl makes this core from AMD's ILA
      .clk(clk), .probe0(busy), .probe1(rd_addr), .probe2(rd_data), .probe3(wr_en), .probe4(wr_addr)
  );

  shared_ram ram (
      .clk(clk), .ps_en(bram_en), .ps_we(bram_we), .ps_addr(bram_addr), .ps_wdata(bram_wdata),
      .ps_rdata(bram_rdata), .rd_addr(rd_addr), .rd_data(rd_data), .wr_en(wr_en),
      .wr_addr(wr_addr), .wr_data(wr_data)
  );

  conj_worker worker (
      .clk(clk), .resetn(resetn), .start(ctrl[0]), .busy(busy), .done(done), .cycles(cycles),
      .rd_addr(rd_addr), .rd_data(rd_data), .wr_en(wr_en), .wr_addr(wr_addr), .wr_data(wr_data)
  );

  assign status = {cycles, 14'd0, done, busy};

endmodule
