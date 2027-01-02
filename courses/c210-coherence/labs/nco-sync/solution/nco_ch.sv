// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// One NCO whose settings change only on an event, the way the RF data converter's do.
//
//   freq, phase   the new settings. They are copied into holding registers when arm is 1.
//   arm           1 for one cycle: apply the held settings on the next event
//   arm_rst       with arm: also set the phase accumulator to zero on that event
//   event_i       the shared update event, 1 for one cycle
//   armed         1 from the cycle after arm until the event that uses it
//   angle         accumulator (top PH_W bits) plus phase offset; full scale is 360 degrees
//
// One shot: an event uses the settings and disarms. An arm in the same cycle as an event is too
// late for that event and waits for the next one.
module nco_ch #(
    parameter int ACC_W = 48,
    parameter int PH_W  = 18
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic signed [ACC_W-1:0] freq,
    input  logic signed [ PH_W-1:0] phase,
    input  logic                    arm,
    input  logic                    arm_rst,
    input  logic                    event_i,
    output logic                    armed,
    output logic signed [ PH_W-1:0] angle
);

  logic signed [ACC_W-1:0] acc, freq_act;
  logic signed [PH_W-1:0] ph_act;
  logic signed [ACC_W-1:0] freq_hld;
  logic signed [PH_W-1:0] ph_hld;
  logic rst_hld, pending;

  assign armed = pending;

  always_ff @(posedge clk) begin
    acc <= acc + freq_act;

    if (event_i && pending) begin
      freq_act <= freq_hld;
      ph_act   <= ph_hld;
      pending  <= 1'b0;
      if (rst_hld) acc <= '0;
    end

    // Last, so that an arm in the event's own cycle stays pending for the next event.
    if (arm) begin
      freq_hld <= freq;
      ph_hld   <= phase;
      rst_hld  <= arm_rst;
      pending  <= 1'b1;
    end

    angle <= $signed(acc[ACC_W-1-:PH_W]) + ph_act;

    if (rst) begin
      acc      <= '0;
      freq_act <= '0;
      ph_act   <= '0;
      pending  <= 1'b0;
      angle    <= '0;
    end
  end

endmodule
