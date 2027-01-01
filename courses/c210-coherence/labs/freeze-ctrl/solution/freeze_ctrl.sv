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
  localparam int QW = $clog2(HOLD + 1);
  localparam int HW = $clog2(DWELL + 1);

  logic want;
  logic [QW-1:0] quiet;
  logic [HW-1:0] hush;

  assign ready  = &level;
  assign want   = force_frz || quiet == QW'(HOLD);
  assign freeze = {N_CH{frz}};

  always_ff @(posedge clk) begin
    meta  <= sig_det;
    level <= meta;

    // How long has at least one channel been quiet? Stop counting at HOLD.
    if (ready) quiet <= '0;
    else if (quiet != QW'(HOLD)) quiet <= quiet + 1'b1;

    // One change, then DWELL cycles of silence.
    if (hush != '0) hush <= hush - 1'b1;
    else if (want != frz) begin
      frz  <= want;
      hush <= HW'(DWELL - 1);
    end

    if (rst) begin
      meta  <= '0;
      level <= '0;
      quiet <= QW'(HOLD);
      hush  <= '0;
      frz   <= 1'b1;
    end
  end

endmodule
