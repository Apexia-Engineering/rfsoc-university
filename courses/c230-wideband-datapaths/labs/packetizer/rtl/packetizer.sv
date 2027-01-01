// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// packetizer: 64-byte beats of samples in, whole Ethernet/IPv4/UDP frames out, for a 512-bit MAC port.
// RFSoC University, 230 module 5.
//
// The input has no ready signal, because an RF-ADC cannot wait. If the MAC side falls behind, whole
// packets are dropped and counted, and the sequence number still advances, so the receiver sees the gap.
// A frame starts only when all of it is in the buffer, so valid never falls in the middle of one.

module packetizer #(
    parameter int BEATS = 128,             // sample beats in a packet: 128 x 64 = 8192 bytes
    parameter int PACKETS = 4,             // packets the buffer holds, a power of 2
    parameter int SAMPLES_PER_BEAT = 16    // I/Q pairs in 64 bytes: the timestamp counts these
) (
    input  logic         clk,
    input  logic         rst,
    // settings: hold them steady while frames go out
    input  logic [47:0]  dst_mac,
    input  logic [47:0]  src_mac,
    input  logic [31:0]  dst_ip,
    input  logic [31:0]  src_ip,
    input  logic [15:0]  dst_port,
    input  logic [15:0]  src_port,
    input  logic [15:0]  stream_id,
    // samples in, oldest in the lowest bits
    input  logic         s_tvalid,
    input  logic [511:0] s_tdata,
    // frames out, to the MAC
    output logic         m_tvalid,
    input  logic         m_tready,
    output logic [511:0] m_tdata,
    output logic [63:0]  m_tkeep,
    output logic         m_tlast,
    // counters
    output logic [31:0]  sent,
    output logic [31:0]  dropped
);
    localparam int BW = $clog2(BEATS);
    localparam int PW = $clog2(PACKETS);
    localparam logic [BW-1:0] LAST = BW'(BEATS - 1);
    localparam int UDP_LEN = 8 + 22 + BEATS * 64;
    localparam int IP_LEN = 20 + UDP_LEN;

    // ------------------------------------------------ write side: one packet slot at a time
    logic [511:0]    mem [0:PACKETS*BEATS-1];
    logic [63:0]     seq_q [0:PACKETS-1];  // sequence number of the packet in each slot
    logic            gap_q [0:PACKETS-1];
    logic [PW:0]     wslot, rslot;         // one extra bit tells full from empty
    logic [BW-1:0]   wbeat;
    logic [63:0]     seq;
    logic            keep_r, keep, gap, full, done;

    assign full = (wslot[PW-1:0] == rslot[PW-1:0]) && (wslot[PW] != rslot[PW]);
    // Decide once, on a packet's first beat, and stand by it: half a packet is worse than none.
    assign keep = 1'b1;                    // YOUR TURN: keep or drop this packet? Decide on its first beat
    assign done = s_tvalid && (wbeat == LAST);

    always_ff @(posedge clk) begin
        if (s_tvalid) begin
            keep_r <= keep;
            wbeat  <= (wbeat == LAST) ? '0 : wbeat + 1'b1;
            if (keep) mem[{wslot[PW-1:0], wbeat}] <= s_tdata;
        end
        if (done) begin
            seq <= seq + 1'b1;             // dropped packets use up a number too
            gap <= !keep;
            if (keep) begin
                seq_q[wslot[PW-1:0]] <= seq;
                gap_q[wslot[PW-1:0]] <= gap;
                wslot <= wslot + 1'b1;     // only now can the read side see it
            end else begin
                dropped <= dropped + 1'b1;
            end
        end
        if (rst) begin
            wbeat   <= '0;
            wslot   <= '0;
            seq     <= '0;
            gap     <= 1'b0;
            keep_r  <= 1'b0;
            dropped <= '0;
        end
    end

    // ------------------------------------------------ the 64-byte header
    function automatic logic [15:0] fold(input logic [31:0] s);      // one's complement sum
        logic [31:0] t;
        t    = 32'(s[15:0]) + 32'(s[31:16]);
        t    = 32'(t[15:0]) + 32'(t[31:16]);
        fold = t[15:0];
    endfunction

    logic [15:0] ip_sum;                   // constant while the settings are: every frame has one length
    always_ff @(posedge clk)
        ip_sum <= ~fold(32'h4500 + 32'(IP_LEN) + 32'h4000 + 32'h4011 + 32'(src_ip[31:16]) + 32'(src_ip[15:0])
                        + 32'(dst_ip[31:16]) + 32'(dst_ip[15:0]));

    logic [63:0]  rseq, rts;
    logic [335:0] net_be;                  // 42 bytes, first byte on the left, as the standards print them
    logic [511:0] header;
    assign rseq   = seq_q[rslot[PW-1:0]];
    assign rts    = rseq * 64'(BEATS * SAMPLES_PER_BEAT);
    assign net_be = {dst_mac, src_mac, 16'h0800,
                     16'h4500, 16'(IP_LEN), 16'h0000, 16'h4000, 16'h4011, ip_sum, src_ip, dst_ip,
                     src_port, dst_port, 16'(UDP_LEN), 16'h0000};
    always_comb begin
        for (int b = 0; b < 42; b++) header[b*8 +: 8] = net_be[(41-b)*8 +: 8];   // network order: big end first
        header[42*8 +: 176] = {rts, rseq, stream_id, 7'd0, gap_q[rslot[PW-1:0]], 8'd1, 16'h5346};  // little-endian
    end

    // ------------------------------------------------ read side: two steps, both held when the MAC is not ready
    logic          busy;                   // past the header, inside a packet
    logic [BW-1:0] rbeat;
    logic          ready_packet, step, go;
    logic          b_valid, b_head, b_last;
    logic [511:0]  rdata, header_r;
    assign ready_packet = (wslot != rslot) || (wbeat != '0);   // YOUR TURN: when is it safe to start a frame?
    assign step         = !m_tvalid || m_tready;
    assign go           = busy || ready_packet;
    assign m_tkeep      = '1;

    always_ff @(posedge clk) begin
        if (step) begin
            // step 1: pick the header or a beat, and read the memory (a registered read, so it maps to block RAM)
            b_valid  <= go;
            b_head   <= !busy;
            b_last   <= busy && (rbeat == LAST);
            header_r <= header;
            rdata    <= mem[{rslot[PW-1:0], rbeat}];
            if (!busy) begin
                busy <= ready_packet;
            end else begin
                rbeat <= (rbeat == LAST) ? '0 : rbeat + 1'b1;
                if (rbeat == LAST) begin
                    busy  <= 1'b0;
                    rslot <= rslot + 1'b1; // the slot is free: its last beat has been read
                    sent  <= sent + 1'b1;
                end
            end
            // step 2: onto the bus
            m_tvalid <= b_valid;
            m_tlast  <= b_last;
            m_tdata  <= b_head ? header_r : rdata;
        end
        if (rst) begin
            m_tvalid <= 1'b0;
            m_tlast  <= 1'b0;
            b_valid  <= 1'b0;
            b_last   <= 1'b0;
            busy     <= 1'b0;
            rbeat    <= '0;
            rslot    <= '0;
            sent     <= '0;
        end
    end
endmodule
