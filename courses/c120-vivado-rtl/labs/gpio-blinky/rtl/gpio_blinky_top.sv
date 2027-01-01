// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The board top level: the block design (processor and AXI GPIO) and the LED controller.
module gpio_blinky_top (
    input  logic [3:0] sw,  // slide switches, high when on
    input  logic [3:0] pb,  // push buttons, high while pressed
    output logic [3:0] led  // white LEDs, high is on
);

  logic        clk, resetn;
  logic [31:0] ctrl, status;

  system_wrapper processor (  // written by Vivado from the block design
      .clk(clk), .resetn(resetn), .ctrl(ctrl), .status(status)
  );

  led_ctrl core (
      .clk(clk), .resetn(resetn), .ctrl(ctrl), .status(status), .sw(sw), .pb(pb), .led(led)
  );

endmodule
