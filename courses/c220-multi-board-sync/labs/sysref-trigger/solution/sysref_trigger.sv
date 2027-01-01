// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// 220 module 2: start on the first SYSREF edge after a trigger, so that every board starts on the
// same one. `waited` says how many clocks passed between the two.
module sysref_trigger (
    input  logic       clk,
    input  logic       rst,
    input  logic       sysref,      // already captured in this clock domain
    input  logic       trig_async,  // from a cable, unrelated to clk
    output logic       start,       // high for one clock
    output logic [7:0] waited       // clocks from the trigger to the SYSREF edge, stops at 255
);
  logic [2:0] trig_sync;
  logic sysref_d;
  logic pending;
  logic [7:0] count;

  wire trig_edge = trig_sync[1] & ~trig_sync[2];
  wire sysref_edge = sysref & ~sysref_d;

  always_ff @(posedge clk) begin
    trig_sync <= {trig_sync[1:0], trig_async};
    sysref_d <= sysref;
    start <= 1'b0;
    if (pending) begin
      if (sysref_edge) begin
        start   <= 1'b1;
        waited  <= count;
        pending <= 1'b0;
      end else if (count != 8'hff) count <= count + 8'd1;
    end else if (trig_edge) begin
      pending <= 1'b1;
      count   <= 8'd1;
    end
    if (rst) begin
      trig_sync <= '0;
      sysref_d <= 1'b0;
      pending <= 1'b0;
      start <= 1'b0;
      waited <= '0;
      count <= '0;
    end
  end
endmodule
