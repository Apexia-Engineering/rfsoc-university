// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fm_discriminator: turns I/Q into frequency. A CORDIC finds the phase of each
// sample with shifts and adds, one step per clock, and the output is how far the
// phase moved since the last sample. 2**16 is one turn per sample.
// golden.discriminator() is the model.
// RFSoC University, F8 module 9.
//
// Your turn. The first half turn, the angle table and the step counter are done.
//   1. Write one CORDIC step. If y is zero or positive, turn the vector clockwise:
//      x gains y >>> i, y loses x >>> i, and the angle gains atan(i). If y is
//      negative, do the opposite. Both lines use the old x and y.
//   2. The output is how far the phase moved since the last sample, not the phase.
// golden.cordic_phase() and golden.discriminator() are the model, and
// `make test BLOCK=disc` checks it.
`default_nettype none

module fm_discriminator #(
  parameter int STEPS = 16,
  parameter int GUARD = 4                     // extra low bits inside the CORDIC
) (
  input  wire                clk,
  input  wire                rst,
  input  wire                s_valid,         // at most one sample every STEPS + 2 clocks
  input  wire  signed [15:0] s_i,
  input  wire  signed [15:0] s_q,
  output logic               m_valid,
  output logic signed [15:0] m_data
);

  localparam int XW = 16 + GUARD + 3;         // the CORDIC stretches the vector by 1.65, and sqrt(2) comes before it
  localparam int AW = 16 + GUARD;             // angle: wraps at one turn, like the phase itself

  // atan(2^-i) as a fraction of a turn, with AW bits.
  function automatic logic [AW-1:0] atan(input logic [3:0] i);
    case (i)
      4'd0:    atan = 20'd131072;
      4'd1:    atan = 20'd77376;
      4'd2:    atan = 20'd40884;
      4'd3:    atan = 20'd20753;
      4'd4:    atan = 20'd10417;
      4'd5:    atan = 20'd5213;
      4'd6:    atan = 20'd2607;
      4'd7:    atan = 20'd1304;
      4'd8:    atan = 20'd652;
      4'd9:    atan = 20'd326;
      4'd10:   atan = 20'd163;
      4'd11:   atan = 20'd81;
      4'd12:   atan = 20'd41;
      4'd13:   atan = 20'd20;
      4'd14:   atan = 20'd10;
      default: atan = 20'd5;
    endcase
  endfunction

  logic signed [XW-1:0] x, y;
  logic        [AW-1:0] a;
  logic        [3:0]    i;
  logic                 busy, done;
  logic        [15:0]   last_phase;
  wire         [15:0]   phase = 16'((a + AW'(1 << (GUARD - 1))) >> GUARD);

  always_ff @(posedge clk) begin
    if (s_valid) begin
      // Turn by 180 degrees if needed, so the vector starts in the right half.
      x <= s_i[15] ? -(XW'(s_i) <<< GUARD) : (XW'(s_i) <<< GUARD);
      y <= s_i[15] ? -(XW'(s_q) <<< GUARD) : (XW'(s_q) <<< GUARD);
      a <= s_i[15] ? AW'(1 << (AW - 1)) : '0;
    end else if (busy) begin
      // Rotate towards y = 0 and add up the angle turned.
      if (!y[XW-1]) begin
        a <= a + atan(i);                     // TODO 1: x and y have to turn as well
      end else begin
        a <= a - atan(i);
      end
    end

    if (rst) begin
      {i, busy, done, m_valid} <= '0;
      last_phase <= '0;
      m_data     <= '0;
    end else begin
      if (s_valid) begin
        i    <= '0;
        busy <= 1'b1;
      end else if (busy) begin
        i    <= i + 1'b1;
        busy <= (i != 4'(STEPS - 1));
      end
      done    <= busy && (i == 4'(STEPS - 1));
      m_valid <= done;
      if (done) begin
        m_data     <= phase;                  // TODO 2: the phase, not how far it moved
        last_phase <= phase;
      end
    end
  end

endmodule

`default_nettype wire
