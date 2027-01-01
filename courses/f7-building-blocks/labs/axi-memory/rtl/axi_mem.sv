// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A memory behind an AXI4 interface, like AMD's AXI BRAM Controller with its RAM.
// 64 bits wide, INCR bursts of 1 to 256 beats, one ID, responses in order.
// LATENCY delays every read by that many clocks, the way DDR does, but the delay
// is a pipeline: up to 8 reads can be waiting at once.
// An address past the end of the memory answers SLVERR.
//
// This version has three mistakes in it, all of them common. It compiles cleanly.
// Run the tests, work back from each symptom to its line, and fix it.
module axi_mem #(
    parameter int DEPTH_LOG2 = 12,         // 2^12 words of 8 bytes: 32 KB
    parameter int LATENCY    = 1           // clocks, 1 or more
) (
    input  logic        aclk,
    input  logic        aresetn,

    input  logic [31:0] s_axi_awaddr,
    input  logic [7:0]  s_axi_awlen,
    input  logic        s_axi_awvalid,
    output logic        s_axi_awready,
    input  logic [63:0] s_axi_wdata,
    input  logic [7:0]  s_axi_wstrb,
    input  logic        s_axi_wlast,
    input  logic        s_axi_wvalid,
    output logic        s_axi_wready,
    output logic [1:0]  s_axi_bresp,
    output logic        s_axi_bvalid,
    input  logic        s_axi_bready,

    input  logic [31:0] s_axi_araddr,
    input  logic [7:0]  s_axi_arlen,
    input  logic        s_axi_arvalid,
    output logic        s_axi_arready,
    output logic [63:0] s_axi_rdata,
    output logic [1:0]  s_axi_rresp,
    output logic        s_axi_rlast,
    output logic        s_axi_rvalid,
    input  logic        s_axi_rready
);
    localparam logic [1:0] OKAY = 2'b00, SLVERR = 2'b10;

    logic [63:0] mem [0:2**DEPTH_LOG2-1];

    logic live;
    always_ff @(posedge aclk) live <= aresetn;

    wire unused = &{1'b0, s_axi_wlast, s_axi_awaddr[2:0], s_axi_araddr[2:0]};

    // ---------------------------------------------------------------- write
    // One address can wait while the burst before it is still moving.
    logic                  aw_full, aw_bad, w_busy, w_bad, w_take, w_end, w_load;
    logic [DEPTH_LOG2-1:0] aw_word, w_word;
    logic [7:0]            aw_len, w_left;

    assign s_axi_awready = live && !aw_full;
    assign s_axi_wready  = w_busy && !(s_axi_bvalid && !s_axi_bready);
    assign w_take        = s_axi_wvalid && s_axi_wready;
    assign w_end         = w_take && w_left == 0;
    assign w_load        = aw_full && (!w_busy || w_end);

    always_ff @(posedge aclk) begin
        if (w_take && !w_bad)
            for (int i = 0; i < 8; i++)
                mem[w_word][8*i+:8] <= s_axi_wdata[8*i+:8];
    end

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            aw_full      <= 1'b0;
            w_busy       <= 1'b0;
            s_axi_bvalid <= 1'b0;
        end else begin
            if (w_load) aw_full <= 1'b0;
            if (s_axi_awvalid && s_axi_awready) begin
                aw_full <= 1'b1;
                aw_word <= s_axi_awaddr[DEPTH_LOG2+2:3];
                aw_len  <= s_axi_awlen;
                aw_bad  <= s_axi_awaddr[31:DEPTH_LOG2+3] != 0;
            end

            if (w_take) begin
                w_word <= w_word + 1'b1;
                w_left <= w_left - 1'b1;
            end
            if (w_end) w_busy <= 1'b0;
            if (w_load) begin
                w_busy <= 1'b1;
                w_word <= aw_word;
                w_left <= aw_len - 1'b1;
                w_bad  <= aw_bad;
            end

            if (s_axi_bready) s_axi_bvalid <= 1'b0;
            if (w_end) begin
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= w_bad ? SLVERR : OKAY;
            end
        end
    end

    // ---------------------------------------------------------------- read
    // Each address is queued with the clock number at which its data is due.
    logic [DEPTH_LOG2-1:0] q_word [0:7];
    logic [7:0]            q_len [0:7], r_left;
    logic [15:0]           q_due [0:7], now, wait_left;
    logic                  q_bad [0:7];
    logic [2:0]            q_wr, q_rd;
    logic [3:0]            q_count;
    logic [DEPTH_LOG2-1:0] r_word;
    logic                  r_busy, r_bad, r_load, r_step, r_end, ar_take, due;

    assign s_axi_arready = live && !q_count[3];
    assign ar_take       = s_axi_arvalid && s_axi_arready;
    assign wait_left     = q_due[q_rd] - now;
    assign due           = q_count != 0 && (wait_left == 0 || wait_left[15]);   // now, or already past
    assign r_step        = r_busy && (!s_axi_rvalid || s_axi_rready);   // fetch the next beat
    assign r_end         = r_step && r_left == 0;
    assign r_load        = due && (!r_busy || r_end);

    always_ff @(posedge aclk) begin
        if (r_step) s_axi_rdata <= r_bad ? 64'd0 : mem[r_word];
    end

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            now          <= '0;
            q_wr         <= '0;
            q_rd         <= '0;
            q_count      <= '0;
            r_busy       <= 1'b0;
            s_axi_rvalid <= 1'b0;
        end else begin
            now <= now + 1'b1;
            if (ar_take) begin
                q_word[q_wr] <= s_axi_araddr[DEPTH_LOG2+2:3];
                q_len[q_wr]  <= s_axi_arlen;
                q_bad[q_wr]  <= s_axi_araddr[31:DEPTH_LOG2+3] != 0;
                q_due[q_wr]  <= now + 16'(LATENCY);
                q_wr         <= q_wr + 1'b1;
            end
            q_count <= q_count + 4'(ar_take) - 4'(r_load);

            if (r_step) begin
                r_word <= r_word + 1'b1;
                r_left <= r_left - 1'b1;
            end
            if (r_end) r_busy <= 1'b0;
            if (r_load) begin
                r_busy <= 1'b1;
                r_word <= q_word[q_rd];
                r_left <= q_len[q_rd] - 1'b1;
                r_bad  <= q_bad[q_rd];
                q_rd   <= q_rd + 1'b1;
            end

            if (s_axi_rready) s_axi_rvalid <= 1'b0;
            if (r_step) begin
                s_axi_rvalid <= 1'b1;
                s_axi_rlast  <= r_left == 0;
                s_axi_rresp  <= r_bad ? SLVERR : OKAY;
            end
        end
    end
endmodule
