// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Reads every word of the IN buffer, conjugates it, and writes it to the same place in OUT.
// A word is one complex sample: I in bits 15:0, Q in bits 31:16, both signed.
//
// A rising edge on `start` begins a run. `busy` is high during it, and `done` from its end until the
// next start. `cycles` is how many clocks the run took.
//
// Timing of the IN buffer: rd_data shows the word at rd_addr TWO clocks after the edge that put
// the address out. The result then goes through one register here.
module conj_worker (
    input  logic        clk,
    input  logic        resetn,
    input  logic        start,
    output logic        busy,
    output logic        done,
    output logic [15:0] cycles,
    output logic [9:0]  rd_addr,
    input  logic [31:0] rd_data,
    output logic        wr_en,
    output logic [9:0]  wr_addr,
    output logic [31:0] wr_data
);

  localparam int LATENCY = 3;  // two for the RAM, one for the result register

  logic start_q = 1'b0;
  logic running = 1'b0;  // addresses are going out
  logic active = 1'b0;   // from start to the last write
  logic [LATENCY:1]      valid_d = '0;
  logic [LATENCY:1][9:0] addr_d = '0;

  assign busy = active;

  always_ff @(posedge clk) begin
    start_q <= start;
    if (!resetn) begin
      running <= 1'b0;
      active  <= 1'b0;
      done    <= 1'b0;
      rd_addr <= '0;
      cycles  <= '0;
    end else if (start && !start_q && !active) begin
      running <= 1'b1;
      active  <= 1'b1;
      done    <= 1'b0;
      rd_addr <= '0;
      cycles  <= '0;
    end else if (active) begin
      cycles <= cycles + 1'b1;
      if (running) begin
        rd_addr <= rd_addr + 1'b1;
        if (rd_addr == 10'd1023) running <= 1'b0;
      end
      if (wr_en && wr_addr == 10'd1023) begin
        active <= 1'b0;
        done   <= 1'b1;
      end
    end
  end

  // I stays as it is, Q changes sign. -32768 has no positive twin in 16 bits, so it becomes 32767.
  always_ff @(posedge clk) begin
    wr_data[15:0]  <= rd_data[15:0];
    wr_data[31:16] <= (rd_data[31:16] == 16'h8000) ? 16'h7FFF : -rd_data[31:16];
  end

  // This version waits for the result register and forgets the RAM. Run the tests, look at what
  // lands where, and make the address and its valid bit wait exactly as long as the data does.
  always_ff @(posedge clk) begin
    addr_d  <= {addr_d[LATENCY-1:1], rd_addr};
    valid_d <= resetn ? {valid_d[LATENCY-1:1], running} : '0;
  end

  assign wr_en   = valid_d[1];
  assign wr_addr = addr_d[1];

endmodule
