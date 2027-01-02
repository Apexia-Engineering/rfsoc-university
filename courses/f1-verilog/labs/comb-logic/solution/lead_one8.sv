// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// lead_one8: where is the highest bit that is set?
//   x = 0010_1100  ->  pos = 5, found = 1
//   x = 0000_0000  ->  pos = 0, found = 0
// A gain control uses this to see how much of a word a signal is filling.

module lead_one8 (
    input  logic [7:0] x,
    output logic [2:0] pos,
    output logic       found
);

  always_comb begin
    pos   = 3'd0;  // the answer when nothing is set
    found = 1'b0;
    for (int i = 0; i < 8; i++) begin
      if (x[i]) begin
        pos   = i[2:0];  // a higher bit comes later in the loop, so it wins
        found = 1'b1;
      end
    end
  end

endmodule
