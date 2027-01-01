// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// heartbeat_top: a complete top level for the RFSoC 4x2. One clock comes in, one
// LED beats, and three LEDs count button presses. RFSoC University, F6 module 2.
module heartbeat_top (
    input  logic       clk200_p,  // 200 MHz differential clock from the board
    input  logic       clk200_n,
    input  logic       pb,        // push button, no clock of its own
    output logic [3:0] led
);

  logic        clk_pad;
  logic        clk;
  logic [26:0] ticks = '0;
  logic [ 2:0] presses = '0;
  (* ASYNC_REG = "TRUE" *)logic [ 2:0] pb_sync = '0;

  // The two halves of the clock pair become one signal, then go onto the clock network.
  IBUFDS ibufds_inst (
      .I (clk200_p),
      .IB(clk200_n),
      .O (clk_pad)
  );
  BUFG bufg_inst (
      .I(clk_pad),
      .O(clk)
  );

  always_ff @(posedge clk) begin
    ticks   <= ticks + 1'b1;
    pb_sync <= {pb_sync[1:0], pb};
    if (pb_sync[1] && !pb_sync[2]) presses <= presses + 1'b1;
  end

  assign led = {presses, ticks[26]};

endmodule
