// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// cic_decim: 6 integrators, keep every 8th value, 6 combs, round. One rail.
// RFSoC University, F4 module 11.
//
// Latency is 13 clocks, from the last sample of a group of 8 to the output it completes.
// Every register is 36 bits, 18 in plus 18 of growth. The integrators wrap, on purpose: the combs
// take differences, and differences of wrapped numbers come out right as long as the answer fits.

module cic_decim #(
    parameter int N = 6,
    parameter int R = 8,
    parameter int GROWTH = 18             // N * log2(R)
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic signed [17:0] x,         // Q1.17
    output logic               out_valid,
    output logic signed [17:0] y          // Q1.17
);
    localparam int W = 18 + GROWTH;
    localparam int C_W = $clog2(R);
    localparam logic signed [W-1:0] HALF = W'(1) <<< (GROWTH - 1);

    logic signed [W-1:0] acc [0:N-1];     // integrators, updated at the input rate
    logic signed [W-1:0] dly [0:N-1];     // comb delays, updated at the output rate
    logic signed [W-1:0] dif [0:N-1];     // comb outputs
    logic [N:1]          iv, cv;          // iv[k]: integrator k-1 has just updated. cv[k]: comb k-1 has.
    logic [C_W-1:0]      count;
    logic                take;            // this integrator output is the 8th

    assign take = iv[N] && (count == C_W'(R - 1));

    always_ff @(posedge clk) begin
        // integrators: each one adds the value the one before it produced for the same sample
        iv <= {iv[N-1:1], in_valid};
        if (in_valid) acc[0] <= acc[0] + W'(x);
        for (int k = 1; k < N; k++)
            if (iv[k]) acc[k] <= acc[k] + acc[k-1];
        if (iv[N]) count <= count + 1'b1;

        // combs: this value minus the one before it
        cv <= {cv[N-1:1], take};
        if (take) begin
            dly[0] <= acc[N-1];
            dif[0] <= acc[N-1] - dly[0];
        end
        for (int k = 1; k < N; k++)
            if (cv[k]) begin
                dly[k] <= dif[k-1];
                dif[k] <= dif[k-1] - dly[k];
            end

        // drop the growth: the gain of 8^6 = 2^18 comes out as a shift
        out_valid <= cv[N];
        y         <= 18'((dif[N-1] + HALF) >>> GROWTH);

        if (rst) begin
            for (int k = 0; k < N; k++) begin
                acc[k] <= '0;
                dly[k] <= '0;
            end
            iv        <= '0;
            cv        <= '0;
            count     <= '0;
            out_valid <= 1'b0;
        end
    end
endmodule
