// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// skewed_bus: wires whose bits take different times to arrive, as routed wires do.
// RFSoC University, F6 module 9. Given.
//
// Bit 0 arrives at once and the top bit SKEW_PS later, the others in between.
// SKEW_PS = 0 is a plain wire, which is what synthesis builds.

module skewed_bus #(
    parameter int WIDTH = 2,
    parameter int SKEW_PS = 0
) (
    input  logic [WIDTH-1:0] d,
    output logic [WIDTH-1:0] q
);

`ifndef SYNTHESIS
  if (SKEW_PS > 0) begin : gen_skew
    for (genvar i = 0; i < WIDTH; i++) begin : gen_bit
      logic late;
      initial late = 1'b0;
      // A nonblocking assignment with a delay lets every edge through, however close together.
      always @(d[i]) late <= #(i * SKEW_PS / (WIDTH - 1) * 1ps) d[i];
      assign q[i] = late;
    end
  end else
`endif
  begin : gen_wire
    assign q = d;
  end

endmodule
