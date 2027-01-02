// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Two ways an interrupt controller can capture the same input. Simplified: one input, no enables.
module irq_capture (
    input  wire clk,
    input  wire rst,
    input  wire intr,
    input  wire ack,
    output reg  isr_level,
    output reg  isr_edge
);

  reg intr_d;

  always @(posedge clk) begin
    intr_d <= rst ? 1'b0 : intr;

    if (rst || ack) isr_level <= 1'b0;
    else if (intr) isr_level <= 1'b1;

    if (rst || ack) isr_edge <= 1'b0;
    else if (intr && !intr_d) isr_edge <= 1'b1;
  end

endmodule
