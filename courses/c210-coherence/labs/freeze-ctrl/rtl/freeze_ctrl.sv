// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Freezes the background calibration of a group of RF-ADCs, all together.
//
//   sig_det[i]  1 while channel i has enough signal to learn from (asynchronous: the RF-ADC's
//               own magnitude detector, or your level meter)
//   force_frz   1 freezes the group whatever the signal does (synchronous to clk)
//   freeze      to int_cal_freeze of every channel; all bits always agree
//
// Rules, from PG269: freeze when a channel has been quiet for longer than HOLD cycles, and never
// change the freeze signal twice within DWELL cycles. At 100 MHz, 100 us is HOLD = 10000 and
// 7 us is DWELL = 700. Out of reset the group is frozen: learning starts once every channel
// has signal.
module freeze_ctrl #(
    parameter int N_CH  = 8,
    parameter int HOLD  = 10000,
    parameter int DWELL = 700
) (
    input  logic            clk,
    input  logic            rst,
    input  logic [N_CH-1:0] sig_det,
    input  logic            force_frz,
    output logic [N_CH-1:0] freeze
);

  logic [N_CH-1:0] meta, level;
  logic ready, frz;

  assign ready  = &level;
  assign freeze = {N_CH{frz}};

  always_ff @(posedge clk) begin
    meta  <= sig_det;
    level <= meta;

    // Your turn. This version follows the detectors directly: it freezes on the first quiet
    // cycle and can change on every clock. Add
    //   a counter of how long the group has not been ready, which stops at HOLD;
    //   a counter that forbids a second change within DWELL cycles;
    //   force_frz.
    frz <= !ready;

    if (rst) begin
      meta  <= '0;
      level <= '0;
      frz   <= 1'b1;
    end
  end

endmodule
