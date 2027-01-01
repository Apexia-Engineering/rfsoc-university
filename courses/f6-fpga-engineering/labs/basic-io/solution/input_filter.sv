// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// input_filter: a clean level from a slow, noisy pin. RFSoC University, F6 module 10
// (reference answer).
//
// The pin is synchronized, then looked at once per tick. q changes only after
// SAMPLES looks in a row disagree with it, so anything shorter is ignored.
// rise is high for one clock when q goes from 0 to 1.

module input_filter #(
    parameter int SAMPLES = 8
) (
    input  logic clk,
    input  logic tick,  // look at the pin now
    input  logic pin,   // asynchronous
    output logic q,
    output logic rise
);

  (* ASYNC_REG = "TRUE" *) logic [1:0] sync;
  logic [$clog2(SAMPLES+1)-1:0] count;

  initial begin
    sync  = '0;
    count = '0;
    q     = 1'b0;
    rise  = 1'b0;
  end

  always_ff @(posedge clk) begin
    sync <= {sync[0], pin};
    rise <= 1'b0;
    if (tick) begin
      if (sync[1] == q) begin
        count <= '0;
      end else if (32'(count) == SAMPLES - 1) begin
        count <= '0;
        q     <= sync[1];
        rise  <= sync[1];
      end else begin
        count <= count + 1'b1;
      end
    end
  end

endmodule
