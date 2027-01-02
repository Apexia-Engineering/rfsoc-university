// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ssr_nco: cosine and sine for L samples every clock. Latency 3.
// RFSoC University, 230 module 1.
//
// Lane k of a word holds sample n L + k. Lane 0 is the oldest and sits in the lowest bits.
// phase_inc is the step per SAMPLE. Hold it steady while the NCO runs.

module ssr_nco #(
    parameter int L = 8,
    parameter SINE_FILE = "../mem/sine.mem"   // path from tests/, where the simulator runs
) (
    input  logic            clk,
    input  logic            rst,
    input  logic            in_valid,
    input  logic [31:0]     phase_inc,
    output logic            out_valid,
    output logic [L*16-1:0] cos_o,
    output logic [L*16-1:0] sin_o
);
    localparam int AW = 10;                   // 1024 points for one whole cycle
    localparam logic [AW-1:0] QUARTER = AW'(1) << (AW - 2);

    logic [31:0] acc, word_phase;             // phase of lane 0
    logic [1:0]  v;

    always_ff @(posedge clk) begin
        v         <= {v[0], in_valid};
        out_valid <= v[1];
        if (in_valid) begin                   // clock 1: one word is L steps
            word_phase <= acc;
            acc        <= acc + 32'(L) * phase_inc;
        end
        if (rst) begin
            acc       <= '0;
            v         <= '0;
            out_valid <= 1'b0;
        end
    end

    for (genvar k = 0; k < L; k++) begin : g_lane
        logic [15:0] rom [0:(1<<AW)-1];       // each lane needs its own two read ports
        initial $readmemh(SINE_FILE, rom);
        logic [31:0] offset, phase;
        logic [AW-1:0] addr;
        assign addr = phase[31 -: AW];
        always_ff @(posedge clk) begin
            offset <= 32'd0;             // YOUR TURN: how far ahead of lane 0 is lane k?
            phase  <= word_phase + offset;    // clock 2: lane k is k samples later
            cos_o[k*16 +: 16] <= rom[addr + QUARTER];     // clock 3
            sin_o[k*16 +: 16] <= rom[addr];
        end
    end
endmodule
