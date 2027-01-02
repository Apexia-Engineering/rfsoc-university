// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// 220 module 2, starter. This starts as soon as it sees the trigger, which is what most first
// designs do. It works on one board. Change it to wait for the next rising edge of sysref.
module sysref_trigger (
    input  logic       clk,
    input  logic       rst,
    input  logic       sysref,      // already captured in this clock domain
    input  logic       trig_async,  // from a cable, unrelated to clk
    output logic       start,       // high for one clock
    output logic [7:0] waited       // clocks from the trigger to the SYSREF edge, stops at 255
);
  logic [2:0] trig_sync;

  wire trig_edge = trig_sync[1] & ~trig_sync[2];

  always_ff @(posedge clk) begin
    trig_sync <= {trig_sync[1:0], trig_async};
    start <= trig_edge;
    waited <= '0;
    if (rst) begin
      trig_sync <= '0;
      start <= 1'b0;
    end
  end
endmodule
