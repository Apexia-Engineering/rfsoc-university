// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_mix: L real samples times cos - j sin, every clock. Latency 3. No lane ever looks at another.
// RFSoC University, 230 module 1.

module ssr_mix #(
    parameter int L = 8
) (
    input  logic            clk,
    input  logic [L*16-1:0] x,
    input  logic [L*16-1:0] cos_i,
    input  logic [L*16-1:0] sin_i,
    output logic [L*16-1:0] i_o,
    output logic [L*16-1:0] q_o
);
    function automatic logic [15:0] round_sat(input logic signed [32:0] v);
        logic signed [32:0] r;
        r = (v + 33'sd16384) >>> 15;
        if (r > 33'sd32767)       round_sat = 16'h7fff;
        else if (r < -33'sd32768) round_sat = 16'h8000;
        else                      round_sat = r[15:0];
    endfunction

    for (genvar k = 0; k < L; k++) begin : g_lane
        logic signed [15:0] xr, cr, sr;
        logic signed [32:0] pi, pq;
        always_ff @(posedge clk) begin
            xr <= x[k*16 +: 16];                          // clock 1
            cr <= cos_i[k*16 +: 16];
            sr <= sin_i[k*16 +: 16];
            pi <= xr * cr;                                // clock 2
            pq <= -(xr * sr);
            i_o[k*16 +: 16] <= round_sat(pi);             // clock 3
            q_o[k*16 +: 16] <= round_sat(pq);
        end
    end
endmodule
