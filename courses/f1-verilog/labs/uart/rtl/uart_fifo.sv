// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// uart_fifo: a serial port with a FIFO in each direction. Given.
//
//   in_*         bytes to send. in_ready is low while the transmit FIFO is full
//   out_*        bytes received, oldest first, each held until out_ready takes it
//   frame_err    high for one clock when a frame had no stop bit
//   rx_lost      high for one clock when a byte arrived and the receive FIFO was full

module uart_fifo #(
    parameter int CLKS_PER_BIT = 868,
    parameter int DEPTH        = 16
) (
    input  logic       clk,
    input  logic       rst,
    // the serial line
    input  logic       rx,
    output logic       tx,
    // bytes to send
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    // bytes received
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data,
    output logic       frame_err,
    output logic       rx_lost
);

  // The smallest bit that the receiver can find the middle of, and the smallest FIFO.
  if (CLKS_PER_BIT < 4 || DEPTH < 2) begin : g_check
    $error("uart_fifo: CLKS_PER_BIT must be 4 or more, and DEPTH 2 or more");
  end

`ifndef SYNTHESIS
  initial if (CLKS_PER_BIT < 4 || DEPTH < 2) $fatal(1, "uart_fifo: bad CLKS_PER_BIT or DEPTH");
`endif

  // Waiver: the FIFOs count their words, and nothing here needs the number.
  // verilator lint_off PINCONNECTEMPTY

  // ------------------------------------------------ send
  logic       tx_full, tx_empty, tx_ready;
  logic [7:0] tx_data;

  assign in_ready = !tx_full;

  fifo_sync #(.W(8), .DEPTH(DEPTH)) tx_fifo (
      .clk, .rst,
      .wr(in_valid), .din(in_data), .full(tx_full),
      .rd(tx_ready), .dout(tx_data), .empty(tx_empty),
      .count()
  );

  uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) sender (
      .clk, .rst,
      .in_valid(!tx_empty), .in_ready(tx_ready), .in_data(tx_data),
      .tx
  );

  // ------------------------------------------------ receive
  logic       rx_valid, rx_full, rx_empty;
  logic [7:0] rx_data;

  uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) receiver (
      .clk, .rst, .rx,
      .valid(rx_valid), .data(rx_data), .frame_err
  );

  fifo_sync #(.W(8), .DEPTH(DEPTH)) rx_fifo (
      .clk, .rst,
      .wr(rx_valid), .din(rx_data), .full(rx_full),
      .rd(out_ready), .dout(out_data), .empty(rx_empty),
      .count()
  );

  // verilator lint_on PINCONNECTEMPTY

  assign out_valid = !rx_empty;

  always_ff @(posedge clk) rx_lost <= !rst && rx_valid && rx_full;

endmodule
