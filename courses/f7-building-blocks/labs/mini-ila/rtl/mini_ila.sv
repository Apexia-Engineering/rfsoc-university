// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The core of every embedded logic analyzer: a memory that records all the time,
// and a trigger that tells it when to stop.
//   arm         one clock high starts a new capture
//   TRIG_POS    how many samples from before the trigger to keep
//   trigger     the probe, masked with trig_mask, equals trig_value
// When done is high, rd_addr 0 is the oldest sample, and the sample that matched
// is at rd_addr = TRIG_POS. rd_data follows rd_addr one clock later.
module mini_ila #(
    parameter int WIDTH      = 16,
    parameter int DEPTH_LOG2 = 6,          // 2^6 = 64 samples
    parameter int TRIG_POS   = 16
) (
    input  logic                  clk,
    input  logic                  rst,
    input  logic [WIDTH-1:0]      probe,
    input  logic [WIDTH-1:0]      trig_value,
    input  logic [WIDTH-1:0]      trig_mask,
    input  logic                  arm,
    output logic                  done,
    input  logic [DEPTH_LOG2-1:0] rd_addr,
    output logic [WIDTH-1:0]      rd_data
);
    localparam int DEPTH = 2**DEPTH_LOG2;

    logic [WIDTH-1:0]      mem [0:DEPTH-1];
    logic [DEPTH_LOG2-1:0] wr_addr;        // goes round and round; always the oldest sample
    logic [DEPTH_LOG2-1:0] count;
    logic                  running, filled, triggered, hit;

    assign hit = ((probe ^ trig_value) & trig_mask) == '0;

    always_ff @(posedge clk) begin
        if (running) mem[wr_addr] <= probe;
        rd_data <= mem[wr_addr + rd_addr];
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            running   <= 1'b0;
            filled    <= 1'b0;
            triggered <= 1'b0;
            done      <= 1'b0;
            wr_addr   <= '0;
            count     <= '0;
        end else if (arm) begin
            running   <= 1'b0;
            filled    <= 1'b0;
            triggered <= 1'b0;
            done      <= 1'b0;
            count     <= '0;
            wr_addr   <= '0;
        end else if (!done) begin
            // This version starts to record when the trigger comes, so it shows what happened
            // after the event and nothing of what led up to it. Your job is to change that:
            //   1. Record from the moment it is armed (running, above), round and round.
            //   2. Ignore triggers until TRIG_POS samples are in memory (filled, count).
            //   3. At the trigger, work out how many more samples to take, and stop after them,
            //      so that the sample that matched ends up at rd_addr = TRIG_POS.
            if (!running) begin
                running <= hit;
            end else begin
                wr_addr <= wr_addr + 1'b1;
                if (wr_addr == DEPTH_LOG2'(DEPTH - 1)) begin
                    running <= 1'b0;
                    done    <= 1'b1;
                end
            end
        end
    end
endmodule
