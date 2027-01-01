// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// capture_ctrl: the controller of a triggered capture, as in an oscilloscope.
// It decides when samples are written to a memory of DEPTH words. It never touches the samples.
//
//   IDLE     nothing to do. arm starts a capture
//   ARMED    waiting for trig
//   CAPTURE  write one sample in every clock where valid is high, DEPTH of them, to 0, 1, 2 ...
//   DONE     finished. done stays high until the next arm, which goes straight to ARMED
//
// The sample that arrives in the same clock as trig is not stored. The next valid one is.

module capture_ctrl #(
    parameter  int DEPTH = 1024,           // a power of two
    localparam int ABITS = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,    // synchronous, active high
    input  logic             arm,
    input  logic             trig,
    input  logic             valid,  // a sample is on the bus in this clock
    output logic             we,     // write enable of the memory
    output logic [ABITS-1:0] addr,
    output logic             done
);

  typedef enum logic [1:0] {
    IDLE,
    ARMED,
    CAPTURE,
    DONE
  } state_t;

  state_t state, next;

  // The state register
  always_ff @(posedge clk) begin
    if (rst) state <= IDLE;
    else state <= next;
  end

  logic last;  // the write to the last address is happening in this clock
  assign last = we && (addr == ABITS'(DEPTH - 1));

  // The next-state logic
  always_comb begin
    next = state;  // stay, unless something below says otherwise
    case (state)
      IDLE:    if (arm) next = ARMED;
      ARMED:   if (trig) next = CAPTURE;
      CAPTURE: if (last) next = DONE;
      DONE:    if (arm) next = ARMED;
      default: next = IDLE;
    endcase
  end

  // The address counts the writes. It is back at 0 after the last one, ready for the next capture.
  always_ff @(posedge clk) begin
    if (rst) addr <= '0;
    else if (we) addr <= addr + 1'b1;
  end

  // The outputs
  assign we   = (state == CAPTURE) && valid;  // Mealy: follows valid within the clock
  assign done = (state == DONE);              // Moore: depends on the state alone

endmodule
