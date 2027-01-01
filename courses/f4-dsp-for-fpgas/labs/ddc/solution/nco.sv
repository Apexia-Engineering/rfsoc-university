// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// nco: cosine and sine from a 32-bit phase accumulator and a quarter-wave table. Latency 3.
// RFSoC University, F4 module 11.
//
// Sample n gets phase n * phase_inc, so the first valid sample after reset gets phase 0.

module nco #(
    parameter TABLE_FILE = "../mem/sine_quarter.mem"  // path from tests/, where the simulator runs
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    input  logic        [31:0] phase_inc,
    output logic               out_valid,
    output logic signed [17:0] cosine,
    output logic signed [17:0] sine
);
    logic signed [17:0] rom [0:1023];     // sin of (i + 1/2) / 4096 turns: one quarter of a wave
    initial $readmemh(TABLE_FILE, rom);

    logic [31:0] phase;
    logic [11:0] addr;                    // the top 12 bits: quadrant, then place in the quadrant
    logic [1:0]  quadrant;
    logic signed [17:0] a, b;             // sine and cosine of the angle inside the quadrant
    logic [2:0]  v;

    always_ff @(posedge clk) begin
        v <= {v[1:0], in_valid};
        // clock 1: take the phase for this sample, step to the next
        if (in_valid) begin
            addr  <= phase[31:20];
            phase <= phase + phase_inc;
        end
        // clock 2: two reads of one table, forwards and backwards
        a        <= rom[addr[9:0]];
        b        <= rom[~addr[9:0]];
        quadrant <= addr[11:10];
        // clock 3: put the quadrant back
        case (quadrant)
            2'd0: begin sine <=  a; cosine <=  b; end
            2'd1: begin sine <=  b; cosine <= -a; end
            2'd2: begin sine <= -a; cosine <= -b; end
            2'd3: begin sine <= -b; cosine <=  a; end
        endcase
        if (rst) begin
            phase <= '0;
            v     <= '0;
        end
    end

    assign out_valid = v[2];
endmodule
