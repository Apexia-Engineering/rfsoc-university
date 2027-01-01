// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cordic_rot: multiplies x + jy by 1.6468 * exp(j*phase) with shifts and adds only.
// One register per stage, so it takes a new sample every clock. Latency 18.
// RFSoC University, F4 module 5.
//
// Write the stage. If the angle still to go is zero or more, turn by +atan(2**-i):
//   x gives up y / 2**i, y gains x / 2**i, and z loses ATAN entry i.
// If it is negative, do the opposite. Use the old x and y on the right-hand side,
// and make sure the shift keeps the sign.
module cordic_rot (
    input  logic               clk,
    input  logic signed [15:0] xi,
    input  logic signed [15:0] yi,
    input  logic signed [15:0] phase,              // a full turn is 2**16
    output logic signed [17:0] xo,
    output logic signed [17:0] yo
);
  localparam int STAGES = 16;
  localparam int W = 22;                           // 16 bits, 2 for growth, 4 guard bits below
  // atan(2**-i) in units of a full turn / 2**20; entry i is ATAN[20*i +: 20].
  localparam logic [20*STAGES-1:0] ATAN = {20'd5, 20'd10, 20'd20, 20'd41, 20'd81, 20'd163, 20'd326, 20'd652, 20'd1304, 20'd2607, 20'd5213, 20'd10417, 20'd20753, 20'd40884, 20'd77376, 20'd131072};

  logic signed [W-1:0] x [0:STAGES];
  logic signed [W-1:0] y [0:STAGES];
  logic signed [19:0] z [0:STAGES];                // the angle still to go
  logic far;

  // The stages reach 99.9 degrees. Beyond +-90, take half a turn first: that is a sign flip.
  assign far = phase[15] ^ phase[14];

  always_ff @(posedge clk) begin
    x[0] <= far ? -(W'(xi) <<< 4) : (W'(xi) <<< 4);
    y[0] <= far ? -(W'(yi) <<< 4) : (W'(yi) <<< 4);
    z[0] <= {phase[15] ^ far, phase[14:0], 4'b0};

    for (int i = 0; i < STAGES; i++) begin
      x[i+1] <= x[i];                              // your stage
      y[i+1] <= y[i];
      z[i+1] <= z[i];
    end

    xo <= 18'((x[STAGES] + W'(8)) >>> 4);          // round the guard bits away
    yo <= 18'((y[STAGES] + W'(8)) >>> 4);
  end
endmodule
