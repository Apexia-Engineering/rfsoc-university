// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// i2c_master: one I2C step at a time. RFSoC University, F6 module 10. Given.
//
// Give it a command while ready is high: START, WRITE a byte, READ a byte, STOP.
// A START while the bus is already yours is a repeated start. Every bit takes four
// quarters of QUARTER clocks: change SDA, release SCL, hold SCL high, pull SCL low.
//
// scl_low and sda_low never drive a 1. They pull the wire low or let go of it, and
// the resistor on the board does the rest:
//     assign scl = scl_low ? 1'b0 : 1'bz;

module i2c_master #(
    parameter int QUARTER = 250  // 100 MHz / (4 x 100 kHz)
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    output logic       ready,
    input  logic [1:0] cmd,        // 0 START, 1 WRITE, 2 READ, 3 STOP
    input  logic [7:0] din,        // byte to write
    input  logic       last,       // READ: answer with NACK, this is the last byte
    output logic [7:0] dout,       // byte read, valid when ready rises
    output logic       nack,       // WRITE: nobody acknowledged
    input  logic       scl_in,     // the pins, as they really are
    input  logic       sda_in,
    output logic       scl_low,
    output logic       sda_low
);

  localparam logic [1:0] START = 2'd0, WRITE = 2'd1, READ = 2'd2, STOP = 2'd3;

  (* ASYNC_REG = "TRUE" *) logic [1:0] scl_sync, sda_sync;
  logic [$clog2(QUARTER)-1:0] timer;
  logic [1:0] quarter;
  logic [1:0] op;
  logic [3:0] bits;  // bits left, 9 for a byte and its acknowledge
  logic [8:0] tx, rx;
  logic busy;

  assign ready = !busy;
  assign dout  = rx[8:1];
  assign nack  = rx[0];

  always_ff @(posedge clk) begin
    scl_sync <= {scl_sync[0], scl_in};
    sda_sync <= {sda_sync[0], sda_in};

    if (rst) begin
      busy    <= 1'b0;
      scl_low <= 1'b0;
      sda_low <= 1'b0;
      timer   <= '0;
      quarter <= '0;
      bits    <= '0;
      op      <= START;
      tx      <= '1;
      rx      <= '1;
    end else if (!busy) begin
      if (valid) begin
        busy    <= 1'b1;
        op      <= cmd;
        bits    <= (cmd == WRITE || cmd == READ) ? 4'd9 : 4'd1;
        tx      <= (cmd == WRITE) ? {din, 1'b1} : {8'hFF, last};
        timer   <= '0;
        quarter <= 2'd0;
      end
    end else if (32'(timer) != QUARTER - 1) begin
      timer <= timer + 1'b1;
      if (timer == '0) begin  // the first clock of each quarter moves the wires
        case (quarter)
          2'd0: sda_low <= (op == START) ? 1'b0 : (op == STOP) ? 1'b1 : ~tx[8];
          2'd1: scl_low <= 1'b0;
          2'd2: begin
            if (op == START) sda_low <= 1'b1;
            if (op == STOP) sda_low <= 1'b0;
            rx <= {rx[7:0], sda_sync[1]};
          end
          2'd3: if (op != STOP) scl_low <= 1'b1;
        endcase
      end
    end else if (!(quarter == 2'd1 && !scl_sync[1])) begin
      // Leave quarter 1 only once SCL is really high: a slow device may hold it low.
      timer   <= '0;
      quarter <= quarter + 1'b1;
      if (quarter == 2'd3) begin
        tx   <= {tx[7:0], 1'b1};
        bits <= bits - 1'b1;
        if (bits == 4'd1) busy <= 1'b0;
      end
    end
  end

endmodule
