// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// N_CH NCOs behind one host port and one gated event.
//
// The host reaches one channel at a time (ch), as a processor writing registers does. gate = 1
// holds back the events, like switching off the SYSREF receiver while the channels are armed.
module nco_bank #(
    parameter int N_CH  = 4,
    parameter int ACC_W = 48,
    parameter int PH_W  = 18
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic [3:0]              ch,
    input  logic signed [ACC_W-1:0] freq,
    input  logic signed [ PH_W-1:0] phase,
    input  logic                    arm,
    input  logic                    arm_rst,
    input  logic                    sysref,
    input  logic                    gate,
    output logic [N_CH-1:0]         armed,
    output logic [N_CH*PH_W-1:0]    angles
);

  logic update;
  assign update = sysref && !gate;

  for (genvar i = 0; i < N_CH; i++) begin : g_ch
    nco_ch #(
        .ACC_W(ACC_W),
        .PH_W (PH_W)
    ) u_nco (
        .clk,
        .rst,
        .freq,
        .phase,
        .arm    (arm && ch == 4'(i)),
        .arm_rst,
        .event_i(update),
        .armed  (armed[i]),
        .angle  (angles[i*PH_W+:PH_W])
    );
  end

endmodule
