// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The smallest useful AXI4-Lite interconnect: one master, two slaves.
// It compares the address with two ranges and forwards the transaction to the
// slave that owns it. An address that nobody owns gets DECERR from here.
// One write and one read can be in progress at a time.
//
// The two slave ports share the address and data wires. Bit 0 of each valid,
// ready and response vector belongs to slave 0, bit 1 to slave 1.
module axil_decode #(
    parameter int ADDR_W = 16,
    parameter int BASE0  = 'h0000,
    parameter int BASE1  = 'h1000,
    parameter int SIZE0  = 12,             // log2 of the range: 12 is 4 KB
    parameter int SIZE1  = 12
) (
    input  logic              aclk,
    input  logic              aresetn,

    input  logic [ADDR_W-1:0] s_axil_awaddr,
    input  logic              s_axil_awvalid,
    output logic              s_axil_awready,
    input  logic [31:0]       s_axil_wdata,
    input  logic [3:0]        s_axil_wstrb,
    input  logic              s_axil_wvalid,
    output logic              s_axil_wready,
    output logic [1:0]        s_axil_bresp,
    output logic              s_axil_bvalid,
    input  logic              s_axil_bready,
    input  logic [ADDR_W-1:0] s_axil_araddr,
    input  logic              s_axil_arvalid,
    output logic              s_axil_arready,
    output logic [31:0]       s_axil_rdata,
    output logic [1:0]        s_axil_rresp,
    output logic              s_axil_rvalid,
    input  logic              s_axil_rready,

    output logic [ADDR_W-1:0] m_axil_awaddr,
    output logic [1:0]        m_axil_awvalid,
    input  logic [1:0]        m_axil_awready,
    output logic [31:0]       m_axil_wdata,
    output logic [3:0]        m_axil_wstrb,
    output logic [1:0]        m_axil_wvalid,
    input  logic [1:0]        m_axil_wready,
    input  logic [3:0]        m_axil_bresp,
    input  logic [1:0]        m_axil_bvalid,
    output logic [1:0]        m_axil_bready,
    output logic [ADDR_W-1:0] m_axil_araddr,
    output logic [1:0]        m_axil_arvalid,
    input  logic [1:0]        m_axil_arready,
    input  logic [63:0]       m_axil_rdata,
    input  logic [3:0]        m_axil_rresp,
    input  logic [1:0]        m_axil_rvalid,
    output logic [1:0]        m_axil_rready
);
    localparam logic [1:0] DECERR = 2'b11;

    // Which slave owns this address? One bit each; 00 means a hole in the map.
    function automatic logic [1:0] owner(input logic [ADDR_W-1:0] addr);
        owner[0] = (addr >> SIZE0) == ADDR_W'(BASE0 >> SIZE0);
        owner[1] = (addr >> SIZE1) == ADDR_W'(BASE1 >> SIZE1);
    endfunction

    logic live;
    always_ff @(posedge aclk) live <= aresetn;

    // ---------------------------------------------------------------- write
    logic       aw_full, w_full, w_sent;   // w_sent: the transaction has been passed on
    logic [1:0] w_sel;

    assign s_axil_awready = live && !aw_full;
    assign s_axil_wready  = live && !w_full;
    assign w_sel          = owner(m_axil_awaddr);
    assign m_axil_bready  = (w_sent && !s_axil_bvalid) ? w_sel : 2'b00;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            aw_full        <= 1'b0;
            w_full         <= 1'b0;
            w_sent         <= 1'b0;
            m_axil_awvalid <= 2'b00;
            m_axil_wvalid  <= 2'b00;
            s_axil_bvalid  <= 1'b0;
        end else begin
            if (s_axil_awvalid && s_axil_awready) begin
                aw_full       <= 1'b1;
                m_axil_awaddr <= s_axil_awaddr;
            end
            if (s_axil_wvalid && s_axil_wready) begin
                w_full       <= 1'b1;
                m_axil_wdata <= s_axil_wdata;
                m_axil_wstrb <= s_axil_wstrb;
            end

            m_axil_awvalid <= m_axil_awvalid & ~m_axil_awready;
            m_axil_wvalid  <= m_axil_wvalid & ~m_axil_wready;

            if (aw_full && w_full && !w_sent) begin
                w_sent         <= 1'b1;
                m_axil_awvalid <= w_sel;
                m_axil_wvalid  <= w_sel;
                if (w_sel == 2'b00) begin          // a hole: answer it here
                    s_axil_bvalid <= 1'b1;
                    s_axil_bresp  <= DECERR;
                end
            end
            if ((m_axil_bvalid & m_axil_bready) != 2'b00) begin
                s_axil_bvalid <= 1'b1;
                s_axil_bresp  <= w_sel[1] ? m_axil_bresp[3:2] : m_axil_bresp[1:0];
            end
            if (s_axil_bvalid && s_axil_bready) begin
                s_axil_bvalid <= 1'b0;
                aw_full       <= 1'b0;
                w_full        <= 1'b0;
                w_sent        <= 1'b0;
            end
        end
    end

    // ---------------------------------------------------------------- read
    logic       ar_full, r_sent;
    logic [1:0] r_sel;

    assign s_axil_arready = live && !ar_full;
    assign r_sel          = owner(m_axil_araddr);
    assign m_axil_rready  = (r_sent && !s_axil_rvalid) ? r_sel : 2'b00;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            ar_full        <= 1'b0;
            r_sent         <= 1'b0;
            m_axil_arvalid <= 2'b00;
            s_axil_rvalid  <= 1'b0;
        end else begin
            if (s_axil_arvalid && s_axil_arready) begin
                ar_full       <= 1'b1;
                m_axil_araddr <= s_axil_araddr;
            end

            m_axil_arvalid <= m_axil_arvalid & ~m_axil_arready;

            if (ar_full && !r_sent) begin
                r_sent         <= 1'b1;
                m_axil_arvalid <= r_sel;
                if (r_sel == 2'b00) begin          // a hole: answer it here
                    s_axil_rvalid <= 1'b1;
                    s_axil_rresp  <= DECERR;
                    s_axil_rdata  <= '0;
                end
            end
            if ((m_axil_rvalid & m_axil_rready) != 2'b00) begin
                s_axil_rvalid <= 1'b1;
                s_axil_rresp  <= r_sel[1] ? m_axil_rresp[3:2] : m_axil_rresp[1:0];
                s_axil_rdata  <= r_sel[1] ? m_axil_rdata[63:32] : m_axil_rdata[31:0];
            end
            if (s_axil_rvalid && s_axil_rready) begin
                s_axil_rvalid <= 1'b0;
                ar_full       <= 1'b0;
                r_sent        <= 1'b0;
            end
        end
    end
endmodule
