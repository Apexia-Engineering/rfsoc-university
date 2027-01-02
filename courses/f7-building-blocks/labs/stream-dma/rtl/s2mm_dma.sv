// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A stream-to-memory DMA engine, small enough to read in one sitting.
//
// It takes one packet from a 64-bit AXI4-Stream and writes it to memory as AXI4
// bursts. Its registers sit at the offsets, and mean what PG021 says they mean,
// for the S2MM channel of AMD's AXI DMA in direct register mode:
//   0x30 DMACR   bit 0 run, bit 2 reset, bit 12 and 14 interrupt enables
//   0x34 DMASR   bit 0 halted, 1 idle, 4 internal, 5 slave, 6 decode error,
//                12 done and 14 error interrupt (write 1 to clear)
//   0x48 DA      destination address
//   0x58 LENGTH  write: size of the buffer in bytes, and start. Read: bytes received
// This is a teaching model, not AMD's core. Whole 8-byte beats only, no TKEEP.
module s2mm_dma #(
    parameter int MAX_BURST = 16           // beats per burst, a power of two, 16 at most
) (
    input  logic        aclk,
    input  logic        aresetn,

    input  logic [7:0]  s_axil_awaddr,
    input  logic        s_axil_awvalid,
    output logic        s_axil_awready,
    input  logic [31:0] s_axil_wdata,
    input  logic [3:0]  s_axil_wstrb,
    input  logic        s_axil_wvalid,
    output logic        s_axil_wready,
    output logic [1:0]  s_axil_bresp,
    output logic        s_axil_bvalid,
    input  logic        s_axil_bready,
    input  logic [7:0]  s_axil_araddr,
    input  logic        s_axil_arvalid,
    output logic        s_axil_arready,
    output logic [31:0] s_axil_rdata,
    output logic [1:0]  s_axil_rresp,
    output logic        s_axil_rvalid,
    input  logic        s_axil_rready,

    input  logic [63:0] s_axis_tdata,
    input  logic        s_axis_tlast,
    input  logic        s_axis_tvalid,
    output logic        s_axis_tready,

    output logic [31:0] m_axi_awaddr,
    output logic [7:0]  m_axi_awlen,       // beats minus one
    output logic [2:0]  m_axi_awsize,
    output logic [1:0]  m_axi_awburst,
    output logic        m_axi_awvalid,
    input  logic        m_axi_awready,
    output logic [63:0] m_axi_wdata,
    output logic [7:0]  m_axi_wstrb,
    output logic        m_axi_wlast,
    output logic        m_axi_wvalid,
    input  logic        m_axi_wready,
    input  logic [1:0]  m_axi_bresp,
    input  logic        m_axi_bvalid,
    output logic        m_axi_bready,

    output logic        irq
);
    // ---------------------------------------------------------------- registers
    logic        wr_en, rd_en, wr_err, rd_err;
    logic [7:0]  wr_addr, rd_addr;
    logic [31:0] wr_data, rd_data;
    logic [3:0]  wr_strb;

    logic        run, flush, ioc_en, err_en;            // DMACR
    logic        idle, int_err, slv_err, dec_err;       // DMASR
    logic        ioc_irq, err_irq;
    logic [31:0] dest;
    logic [22:0] length;                                // in beats
    logic        active;                                // a transfer is in progress
    logic        failed, quiet, start;

    axil_bus #(.ADDR_W(8)) regs (.*);

    wire unused = &{1'b0, wr_strb, rd_en};              // registers here take whole words

    assign failed = int_err || slv_err || dec_err;
    assign start  = wr_en && wr_addr == 8'h58 && wr_data[25:3] != 0 && run && !active && !flush;
    assign irq    = (ioc_irq && ioc_en) || (err_irq && err_en);

    always_comb begin
        rd_err = 1'b0;
        case (rd_addr)
            8'h30:   rd_data = {17'b0, err_en, 1'b0, ioc_en, 9'b0, flush, 1'b1, run};
            8'h34:   rd_data = {17'b0, err_irq, 1'b0, ioc_irq, 5'b0, dec_err, slv_err, int_err,
                                2'b0, idle, !run && !active};
            8'h48:   rd_data = dest;
            8'h58:   rd_data = {6'b0, length, 3'b0};
            default: begin
                rd_data = '0;
                rd_err  = 1'b1;
            end
        endcase
        wr_err = wr_addr != 8'h30 && wr_addr != 8'h34 && wr_addr != 8'h48 && wr_addr != 8'h58;
    end

    // ---------------------------------------------------------------- stream side
    // Beats go into a 64-deep FIFO. Each time a burst is complete, its length goes
    // into a small queue, so the memory side only starts bursts whose data is all here.
    logic [63:0] fifo [0:63];
    logic [5:0]  fifo_wr, fifo_rd;
    logic [6:0]  fifo_count;
    logic [3:0]  queue [0:3];
    logic [1:0]  q_wr, q_rd;
    logic [2:0]  q_count;
    logic [22:0] left, got;                             // beats of buffer left, beats taken
    logic [28:0] in_addr;                               // where the next beat will land, / 8
    logic [3:0]  in_burst;                              // beats already in this burst
    logic        in_done;                               // TLAST has arrived
    logic        take, end_burst, pop, load;

    assign s_axis_tready = active && !in_done && !failed && !flush && left != 0
                           && !fifo_count[6] && !q_count[2];
    assign take          = s_axis_tvalid && s_axis_tready;

    // A burst ends at the last beat of the packet, at the last beat of the buffer, at
    // MAX_BURST beats, or at the last beat before a 4 KB boundary, whichever comes first.
    // Your code: this line knows only one of the four reasons. Add the other three.
    // in_addr counts 8-byte beats, so think about which of its bits say "last beat of a page".
    assign end_burst = in_burst == 4'(MAX_BURST - 1);

    // ---------------------------------------------------------------- memory side
    logic [28:0] out_addr;
    logic [3:0]  w_left;
    logic [2:0]  pending;                               // bursts with no response yet

    assign m_axi_awsize  = 3'd3;                        // 2^3 = 8 bytes per beat
    assign m_axi_awburst = 2'b01;                       // INCR
    assign m_axi_wstrb   = 8'hFF;
    assign m_axi_wdata   = fifo[fifo_rd];
    assign m_axi_wlast   = w_left == 0;
    assign m_axi_bready  = 1'b1;
    assign pop           = m_axi_wvalid && m_axi_wready;
    assign load          = q_count != 0 && pending != 3'd7
                           && (!m_axi_awvalid || m_axi_awready)
                           && (!m_axi_wvalid || (pop && m_axi_wlast));
    assign quiet         = q_count == 0 && !m_axi_awvalid && !m_axi_wvalid && pending == 0;

    always_ff @(posedge aclk) begin
        if (take) fifo[fifo_wr] <= s_axis_tdata;
        if (take && end_burst) queue[q_wr] <= in_burst;

        if (!aresetn || (flush && quiet)) begin
            run <= 1'b0; flush <= 1'b0; ioc_en <= 1'b0; err_en <= 1'b0;
            idle <= 1'b0; int_err <= 1'b0; slv_err <= 1'b0; dec_err <= 1'b0;
            ioc_irq <= 1'b0; err_irq <= 1'b0; active <= 1'b0; in_done <= 1'b0;
            dest <= '0; length <= '0; left <= '0; got <= '0;
            fifo_wr <= '0; fifo_rd <= '0; fifo_count <= '0;
            q_wr <= '0; q_rd <= '0; q_count <= '0; in_burst <= '0;
            m_axi_awvalid <= 1'b0; m_axi_wvalid <= 1'b0; pending <= '0;
        end else begin
            // ---- register writes
            if (wr_en) begin
                case (wr_addr)
                    8'h30: begin
                        run    <= wr_data[0];
                        ioc_en <= wr_data[12];
                        err_en <= wr_data[14];
                        if (wr_data[2]) flush <= 1'b1;
                    end
                    8'h34: begin
                        if (wr_data[12]) ioc_irq <= 1'b0;
                        if (wr_data[14]) err_irq <= 1'b0;
                    end
                    8'h48: dest <= wr_data;
                    default: ;
                endcase
            end
            if (start) begin
                active   <= 1'b1;
                idle     <= 1'b0;
                in_done  <= 1'b0;
                left     <= wr_data[25:3];
                got      <= '0;
                in_burst <= '0;
                in_addr  <= dest[31:3];
                out_addr <= dest[31:3];
            end

            // ---- stream side
            if (take) begin
                fifo_wr  <= fifo_wr + 1'b1;
                left     <= left - 1'b1;
                got      <= got + 1'b1;
                in_addr  <= in_addr + 1'b1;
                in_burst <= end_burst ? 4'd0 : in_burst + 1'b1;
                if (s_axis_tlast) in_done <= 1'b1;
                if (end_burst) q_wr <= q_wr + 1'b1;
            end
            // The buffer is full, TLAST has not come, and there is more: the packet is too long.
            if (active && !in_done && left == 0 && s_axis_tvalid) int_err <= 1'b1;

            // ---- memory side
            if (load) begin
                m_axi_awvalid <= 1'b1;
                m_axi_awaddr  <= {out_addr, 3'b0};
                m_axi_awlen   <= {4'b0, queue[q_rd]};
                out_addr      <= out_addr + 29'(queue[q_rd]) + 1'b1;
                m_axi_wvalid  <= 1'b1;
                w_left        <= queue[q_rd];
                q_rd          <= q_rd + 1'b1;
            end else begin
                if (m_axi_awready) m_axi_awvalid <= 1'b0;
                if (pop) begin
                    w_left <= w_left - 1'b1;
                    if (m_axi_wlast) m_axi_wvalid <= 1'b0;
                end
            end
            if (pop) fifo_rd <= fifo_rd + 1'b1;
            if (m_axi_bvalid && m_axi_bresp == 2'b10) slv_err <= 1'b1;
            if (m_axi_bvalid && m_axi_bresp == 2'b11) dec_err <= 1'b1;

            fifo_count <= fifo_count + 7'(take) - 7'(pop);
            q_count    <= q_count + 3'(take && end_burst) - 3'(load);
            pending    <= pending + 3'(load) - 3'(m_axi_bvalid);

            // ---- the end of a transfer
            if (active && quiet && (in_done || failed)) begin
                active <= 1'b0;
                length <= got;
                if (failed) begin
                    run     <= 1'b0;
                    err_irq <= 1'b1;
                end else begin
                    idle    <= 1'b1;
                    ioc_irq <= 1'b1;
                end
            end
        end
    end
endmodule
