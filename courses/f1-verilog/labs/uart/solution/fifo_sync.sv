// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fifo_sync: a first-in, first-out buffer with one clock.
//
// The specification:
//   - wr stores din, unless the FIFO is full: then the word is dropped and nothing changes
//   - dout shows the oldest word whenever empty is low, with no clock of delay
//   - rd removes the oldest word, unless the FIFO is empty: then nothing changes
//   - wr and rd in the same clock both work, whenever each of them is allowed
//   - count is the number of words inside, 0 to DEPTH
//   - any DEPTH of 2 or more, powers of two or not

module fifo_sync #(
    parameter int W     = 8,
    parameter int DEPTH = 16,
    localparam int AW   = $clog2(DEPTH),
    localparam int NW   = $clog2(DEPTH + 1)
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          wr,
    input  logic [W-1:0]  din,
    output logic          full,
    input  logic          rd,
    output logic [W-1:0]  dout,
    output logic          empty,
    output logic [NW-1:0] count
);

  logic [W-1:0]  mem [0:DEPTH-1];
  logic [AW-1:0] head, tail;  // head: the oldest word. tail: where the next one goes
  logic          do_wr, do_rd;

  assign full  = (count == NW'(DEPTH));
  assign empty = (count == '0);
  assign do_wr = wr && !full;
  assign do_rd = rd && !empty;
  assign dout  = mem[head];

  always_ff @(posedge clk) if (do_wr) mem[tail] <= din;

  always_ff @(posedge clk) begin
    if (rst) begin
      head  <= '0;
      tail  <= '0;
      count <= '0;
    end else begin
      if (do_wr) tail <= (tail == AW'(DEPTH - 1)) ? '0 : tail + 1'b1;
      if (do_rd) head <= (head == AW'(DEPTH - 1)) ? '0 : head + 1'b1;
      count <= count + NW'(do_wr) - NW'(do_rd);
    end
  end

endmodule
