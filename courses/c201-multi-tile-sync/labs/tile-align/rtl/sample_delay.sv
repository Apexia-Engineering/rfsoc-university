// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Delay a stream of LANES samples per clock by 0 to 31 samples. Lane 0 is the oldest sample.

module sample_delay #(
    parameter int LANES  = 8,
    parameter int SAMP_W = 16
) (
    input  logic                    clk,
    input  logic [4:0]              amount,
    input  logic [LANES*SAMP_W-1:0] din,
    output logic [LANES*SAMP_W-1:0] dout
);

    localparam int WORD_W = LANES * SAMP_W;
    localparam int OLD = (31 + LANES - 1) / LANES;  // words of history for 31 samples

    logic [(OLD+1)*WORD_W-1:0] hist = '0;

    // The newest word sits at the top, so a bigger shift from the top reaches older samples.
    always_ff @(posedge clk) begin
        hist <= {din, hist[(OLD+1)*WORD_W-1:WORD_W]};
        dout <= WORD_W'(hist >> ((OLD * LANES - int'(amount)) * SAMP_W));
    end

endmodule
