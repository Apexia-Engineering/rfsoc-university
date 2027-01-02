// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// uart_rx: receives 8N1 frames by sampling the line in the middle of each bit.
//
// The specification:
//   1. rx comes from outside and has no relation to clk. Pass it through two flip-flops, and use
//      only the second one.
//   2. In IDLE, a low line may be the start of a frame. Wait half a bit, and look again. If the
//      line is high, it was a glitch: go back to IDLE.
//   3. Then sample every CLKS_PER_BIT clocks: eight data bits, lowest first, and the stop bit.
//   4. If the stop bit is 1, show the byte on data with valid high for one clock. If it is 0,
//      raise frame_err for one clock instead, and wait for the line to go high before you look for
//      the next start bit.

module uart_rx #(
    parameter int CLKS_PER_BIT = 868
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data,
    output logic       frame_err
);

  localparam int CW = $clog2(CLKS_PER_BIT);
  localparam logic [CW-1:0] FULL_BIT = CW'(CLKS_PER_BIT - 1);
  localparam logic [CW-1:0] HALF_BIT = CW'(CLKS_PER_BIT / 2 - 1);

  typedef enum logic [2:0] {IDLE, START, DATA, STOP, LINE_LOW} state_t;

  state_t        state;
  // The attribute tells Vivado that these two belong together: keep both, and place them side by side.
  (* async_reg = "true" *) logic rx_meta, rx_sync;
  logic [CW-1:0] clks;     // clocks to wait before the next sample, minus one
  logic [2:0]    bit_idx;
  logic [7:0]    shreg;

  always_ff @(posedge clk) begin
    rx_meta <= rx;       // may be caught in mid-change
    rx_sync <= rx_meta;  // has had a whole clock to settle
  end

  always_ff @(posedge clk) begin
    valid     <= 1'b0;
    frame_err <= 1'b0;
    if (rst) begin
      state <= LINE_LOW;  // start from a line that is known to be idle
    end else if (state == IDLE) begin
      clks    <= HALF_BIT;
      bit_idx <= 3'd0;
      if (!rx_sync) state <= START;
    end else if (state == LINE_LOW) begin
      if (rx_sync) state <= IDLE;
    end else if (clks != '0) begin
      clks <= clks - 1'b1;
    end else begin
      clks <= FULL_BIT;
      case (state)
        START:   state <= rx_sync ? IDLE : DATA;
        DATA: begin
          shreg   <= {rx_sync, shreg[7:1]};
          bit_idx <= bit_idx + 1'b1;
          if (bit_idx == 3'd7) state <= STOP;
        end
        default: begin  // STOP
          valid     <= rx_sync;
          frame_err <= !rx_sync;
          if (rx_sync) data <= shreg;
          state <= rx_sync ? IDLE : LINE_LOW;
        end
      endcase
    end
  end

endmodule
