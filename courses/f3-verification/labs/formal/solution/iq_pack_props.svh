// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What must always be true of iq_pack. Reference answer for F3 module 6.
// The design includes this file at its end, so the properties can see every signal inside it.
// Only forms that Icarus, Verilator and Yosys all accept: a plain assert, assume or cover in a
// clocked block, with "the clock before" kept in registers of our own.

    // ---------------------------------------------------------------- how a simulation starts
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);          // one clock of reset, then anything goes

    // ---------------------------------------------------------------- step 1: the AXI rules
    logic        waiting;                            // on the last edge a pair was offered, not taken
    logic [32:0] offered;
    always_ff @(posedge clk) begin
        waiting <= !rst && m_tvalid && !m_tready;
        offered <= {m_tlast, m_tdata};
        if (started && !rst && waiting) begin
            assert (m_tvalid);                       // an offer cannot be withdrawn
            assert ({m_tlast, m_tdata} == offered);  // or changed
        end
    end

    // ---------------------------------------------------------------- step 2: the right answer
    // A model, written from the specification: which sample comes next, and which pair is due.
    logic        ref_have_i, ref_due;
    logic [15:0] ref_i;
    logic [32:0] ref_pair;
    always_ff @(posedge clk) begin
        if (rst) begin
            ref_have_i <= 1'b0;
            ref_due    <= 1'b0;
        end else begin
            if (m_tready) ref_due <= 1'b0;
            if (s_tvalid && s_tready) begin
                ref_have_i <= !ref_have_i;
                if (ref_have_i) begin
                    ref_pair <= {s_tlast, s_tdata, ref_i};
                    ref_due  <= 1'b1;
                end else begin
                    ref_i <= s_tdata;
                end
            end
        end
    end
    always_ff @(posedge clk) begin
        if (started && !rst) begin
            assert (m_tvalid == ref_due);            // valid says exactly "a pair is due"
            if (ref_due) assert ({m_tlast, m_tdata} == ref_pair);
            if (m_tready) assert (s_tready);         // with nobody waiting, the input never pauses
        end
    end

    // ---------------------------------------------------------------- step 3: help for the proof
    // These tie the model to the design's own registers. They say nothing new about the outputs,
    // but without them induction may start from a state where the two disagree.
    always_ff @(posedge clk) begin
        if (started && !rst) begin
            assert (have_i == ref_have_i);
            if (ref_have_i) assert (i_held == ref_i);
        end
    end

    // ---------------------------------------------------------------- is any of this reachable?
    always_ff @(posedge clk) begin
        if (started && !rst) begin
            cover (m_tvalid && !m_tready);           // a stall
            cover (waiting && m_tvalid && m_tready && m_tlast);   // a stalled last pair, then taken
        end
    end
