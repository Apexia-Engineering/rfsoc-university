// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The top level: the block design with the processor, and our logic beside it.
module first_build_top (
    output logic [3:0] led  // the four white LEDs, high is on
);

  logic clk, resetn;

  system_wrapper processor (.clk(clk), .resetn(resetn));  // written by Vivado from the block design

  first_build core (.clk(clk), .resetn(resetn), .led(led));

endmodule
