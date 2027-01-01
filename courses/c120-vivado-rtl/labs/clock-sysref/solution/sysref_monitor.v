// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// sysref_monitor: capture SYSREF in the PL, hand it on, and measure whether it arrives steadily.
// RFSoC University, 120 module 10.
//
//   sysref_q   SYSREF after two registers, for the converter IP's user_sysref_adc / _dac
//   period     clocks between the last two rising edges
//   steady     the last 16 periods were all the same. Goes low at the first one that differs
//
// With a legal SYSREF that meets setup and hold, period never changes. If it moves by one
// clock, the edge is being sampled while it changes, and synchronization built on it is a lottery.

`default_nettype none

module sysref_monitor (
  input  wire        aclk,
  input  wire        aresetn,
  input  wire        sysref,           // from the input buffer, synchronous to aclk by design
  output wire        sysref_q,
  output reg  [15:0] period,
  output reg         steady
);

  reg s1, s2, s3;
  reg [15:0] count;
  reg [4:0]  same;                     // equal periods in a row, up to 16
  reg        first;                    // the first edge after reset ends no period

  always @(posedge aclk) begin
    s1 <= sysref;
    s2 <= s1;
    s3 <= s2;
  end
  assign sysref_q = s2;
  wire rise = s2 & ~s3;

  always @(posedge aclk) begin
    if (!aresetn) begin
      count  <= 16'd0;
      period <= 16'd0;
      same   <= 5'd0;
      steady <= 1'b0;
      first  <= 1'b1;
    end else if (rise) begin
      count <= 16'd1;                  // this clock is the first of the next period
      first <= 1'b0;
      if (!first) begin
        period <= count;
        if (count != period) begin
          same   <= 5'd1;
          steady <= 1'b0;
        end else begin
          if (same != 5'd16) same <= same + 5'd1;
          steady <= (same >= 5'd15);
        end
      end
    end else if (count != 16'hFFFF)
      count <= count + 16'd1;
  end

endmodule

`default_nettype wire
