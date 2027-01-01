// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// What must always be true of iq_pack. Yours to finish.
// The design includes this file at its end, so the properties can see every signal inside it.
// Use only a plain assert, assume or cover in a clocked block. To compare with the clock before,
// keep the old value in a register of your own, as `waiting` does.

    // ---------------------------------------------------------------- how a simulation starts
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);          // one clock of reset, then anything goes

    // ---------------------------------------------------------------- step 1: the AXI rules
    logic waiting;                                   // on the last edge a pair was offered, not taken
    always_ff @(posedge clk) begin
        waiting <= !rst && m_tvalid && !m_tready;
        if (started && !rst && waiting) begin
            assert (m_tvalid);                       // an offer cannot be withdrawn
            // Yours: and it cannot be changed. Which two outputs must hold still?
        end
    end

    // ---------------------------------------------------------------- step 2: the right answer
    // Yours: a small model with registers of its own. It remembers I, builds the pair when Q
    // arrives, and knows when a pair is due. Then assert that the outputs agree with it, and that
    // the input never pauses while m_tready is 1.

    // ---------------------------------------------------------------- is any of this reachable?
    always_ff @(posedge clk) begin
        if (started && !rst) begin
            cover (m_tvalid && !m_tready);           // a stall
        end
    end
