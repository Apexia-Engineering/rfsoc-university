// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sdf2: one single-path delay feedback stage with a delay line of two samples, and no
// scaling, twiddle or output register, so the order of events is easy to see.
// Used by sdf-stage.wave.json.
module sdf2 (
    input  logic       clk,
    input  logic       start,
    input  logic [7:0] x,
    output logic [7:0] old,
    output logic [7:0] y
);
  logic [7:0] d0, d1;
  logic [1:0] cnt, pos;

  assign pos = start ? 2'd0 : cnt;
  assign old = d1;
  assign y   = pos[1] ? old + x : old;

  always_ff @(posedge clk) begin
    cnt <= pos + 2'd1;
    d0  <= pos[1] ? old - x : x;
    d1  <= d0;
  end
endmodule
