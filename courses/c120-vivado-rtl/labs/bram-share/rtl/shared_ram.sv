// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two buffers of 1,024 32-bit words between the processor and the logic. Each has one writer.
//   IN    the processor writes it (and can read it back), the logic reads it
//   OUT   the logic writes it, the processor reads it
//
// The processor's port connects to an AXI BRAM controller. Its address counts BYTES:
//   bits 1:0 pick a byte, bits 11:2 a word, bit 12 picks the buffer (0 is IN, 1 is OUT).
//   It reads with a latency of one clock, which is what the controller expects.
// The logic's addresses count WORDS, and its reads take two clocks: the RAM and its output register.
module shared_ram (
    input  logic        clk,
    input  logic        ps_en,
    input  logic [3:0]  ps_we,
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic [12:0] ps_addr,  // bits 1:0 are not needed: ps_we says which bytes
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic [31:0] ps_wdata,
    output logic [31:0] ps_rdata,
    input  logic [9:0]  rd_addr,
    output logic [31:0] rd_data,
    input  logic        wr_en,
    input  logic [9:0]  wr_addr,
    input  logic [31:0] wr_data
);

  logic [31:0] mem_in[1024];
  logic [31:0] mem_out[1024];
  initial for (int i = 0; i < 1024; i++) {mem_in[i], mem_out[i]} = '0;

  logic [31:0] ps_in, ps_out, rd_ram;
  logic        ps_is_out;
  wire [9:0]   ps_word = ps_addr[11:2];

  always_ff @(posedge clk) begin
    if (ps_en) begin
      for (int b = 0; b < 4; b++)
        if (ps_we[b] && !ps_addr[12]) mem_in[ps_word][8*b+:8] <= ps_wdata[8*b+:8];
      ps_in <= mem_in[ps_word];
    end
    rd_ram  <= mem_in[rd_addr];
    rd_data <= rd_ram;
  end

  always_ff @(posedge clk) begin
    if (wr_en) mem_out[wr_addr] <= wr_data;
    if (ps_en) begin
      ps_out    <= mem_out[ps_word];
      ps_is_out <= ps_addr[12];
    end
  end

  assign ps_rdata = ps_is_out ? ps_out : ps_in;

endmodule
