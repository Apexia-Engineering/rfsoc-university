// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The row counter inside a CASPER block: it runs freely, and a sync pulse sets it back to 0.
module frame_count (
    input            clk,
    input            rst,
    input            sync,
    output reg [1:0] n
);
    always @(posedge clk)
        if (rst || sync) n <= 2'd0;
        else             n <= n + 2'd1;
endmodule
