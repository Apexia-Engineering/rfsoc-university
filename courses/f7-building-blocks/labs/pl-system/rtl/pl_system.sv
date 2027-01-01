// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A complete capture system out of the blocks of this course.
//
//   sample_gen -> axis_fifo -> TLAST counter -> axis_skid -> s2mm_dma -> axi_mem
//
// The processor reaches it through one AXI4-Lite port:
//   0x0000  axil_regs   CTRL bit 0 runs the source, bits 15:8 are its gap
//                       LEN is the number of beats in a packet, 0 for no TLAST at all
//                       STATUS bit 0 is set when a beat of the packet was dropped
//                       COUNT is the number of beats dropped that way
//   0x1000  s2mm_dma    the registers of PG021's S2MM channel
// and reads the captured samples from the memory through an AXI4 read port.
module pl_system #(
    parameter int FIFO_LOG2 = 6
) (
    input  logic        aclk,
    input  logic        aresetn,

    input  logic [15:0] s_axil_awaddr,
    input  logic        s_axil_awvalid,
    output logic        s_axil_awready,
    input  logic [31:0] s_axil_wdata,
    input  logic [3:0]  s_axil_wstrb,
    input  logic        s_axil_wvalid,
    output logic        s_axil_wready,
    output logic [1:0]  s_axil_bresp,
    output logic        s_axil_bvalid,
    input  logic        s_axil_bready,
    input  logic [15:0] s_axil_araddr,
    input  logic        s_axil_arvalid,
    output logic        s_axil_arready,
    output logic [31:0] s_axil_rdata,
    output logic [1:0]  s_axil_rresp,
    output logic        s_axil_rvalid,
    input  logic        s_axil_rready,

    input  logic [31:0] s_axi_araddr,
    input  logic [7:0]  s_axi_arlen,
    input  logic        s_axi_arvalid,
    output logic        s_axi_arready,
    output logic [63:0] s_axi_rdata,
    output logic [1:0]  s_axi_rresp,
    output logic        s_axi_rlast,
    output logic        s_axi_rvalid,
    input  logic        s_axi_rready,

    input  logic        mem_busy,          // stands for other users of the memory
    output logic        irq
);
    // ---------------------------------------------------------------- control
    logic [15:0] m_awaddr, m_araddr;
    logic [31:0] m_wdata;
    logic [3:0]  m_wstrb, m_bresp, m_rresp;
    logic [1:0]  m_awvalid, m_awready, m_wvalid, m_wready, m_bvalid, m_bready;
    logic [1:0]  m_arvalid, m_arready, m_rvalid, m_rready;
    logic [63:0] m_rdata;
    logic [31:0] ctrl, len, drops;
    logic        dropped, lost;

    wire unused = &{1'b0, ctrl[31:16], ctrl[7:1], m_awaddr[15:12], m_araddr[15:12], awsize, awburst};

    axil_decode decode (
        .aclk, .aresetn,
        .s_axil_awaddr, .s_axil_awvalid, .s_axil_awready, .s_axil_wdata, .s_axil_wstrb, .s_axil_wvalid, .s_axil_wready,
        .s_axil_bresp, .s_axil_bvalid, .s_axil_bready, .s_axil_araddr, .s_axil_arvalid, .s_axil_arready,
        .s_axil_rdata, .s_axil_rresp, .s_axil_rvalid, .s_axil_rready,
        .m_axil_awaddr(m_awaddr), .m_axil_awvalid(m_awvalid), .m_axil_awready(m_awready),
        .m_axil_wdata(m_wdata), .m_axil_wstrb(m_wstrb), .m_axil_wvalid(m_wvalid), .m_axil_wready(m_wready),
        .m_axil_bresp(m_bresp), .m_axil_bvalid(m_bvalid), .m_axil_bready(m_bready),
        .m_axil_araddr(m_araddr), .m_axil_arvalid(m_arvalid), .m_axil_arready(m_arready),
        .m_axil_rdata(m_rdata), .m_axil_rresp(m_rresp), .m_axil_rvalid(m_rvalid), .m_axil_rready(m_rready)
    );

    axil_regs #(.ADDR_W(12)) regs (
        .aclk, .aresetn,
        .s_axil_awaddr(m_awaddr[11:0]), .s_axil_awvalid(m_awvalid[0]), .s_axil_awready(m_awready[0]),
        .s_axil_wdata(m_wdata), .s_axil_wstrb(m_wstrb), .s_axil_wvalid(m_wvalid[0]), .s_axil_wready(m_wready[0]),
        .s_axil_bresp(m_bresp[1:0]), .s_axil_bvalid(m_bvalid[0]), .s_axil_bready(m_bready[0]),
        .s_axil_araddr(m_araddr[11:0]), .s_axil_arvalid(m_arvalid[0]), .s_axil_arready(m_arready[0]),
        .s_axil_rdata(m_rdata[31:0]), .s_axil_rresp(m_rresp[1:0]), .s_axil_rvalid(m_rvalid[0]), .s_axil_rready(m_rready[0]),
        .ctrl, .len, .event_in({3'b0, lost}), .count_in(drops)
    );

    // ---------------------------------------------------------------- samples
    logic [63:0] gen_data, fifo_data, skid_data;
    logic        gen_valid, fifo_valid, fifo_ready, fifo_last, skid_valid, skid_ready, skid_last;
    logic [31:0] beat;                     // beats of this packet that have left the FIFO
    logic [31:0] taken;                    // beats that have gone into the FIFO
    logic        gen_valid_q;
    wire         run = ctrl[0];

    sample_gen gen (.aclk, .enable(run), .gap(ctrl[15:8]), .m_axis_tdata(gen_data), .m_axis_tvalid(gen_valid));

    axis_fifo #(.WIDTH(64), .DEPTH_LOG2(FIFO_LOG2)) fifo (
        .aclk, .aresetn(aresetn && run), .s_axis_tdata(gen_data), .s_axis_tvalid(gen_valid), .dropped,
        .m_axis_tdata(fifo_data), .m_axis_tvalid(fifo_valid), .m_axis_tready(fifo_ready)
    );

    // TLAST is counted after the FIFO, where no beat can be lost any more. In front of it, one
    // dropped beat could take the TLAST with it, and the DMA would wait for ever.
    assign fifo_last = len != 0 && beat == len - 1;

    always_ff @(posedge aclk) begin
        if (!aresetn || !run) begin
            beat  <= '0;
        end else if (fifo_valid && fifo_ready) begin
            beat <= fifo_last ? '0 : beat + 1'b1;
        end
        if (!aresetn)     drops <= '0;
        else if (lost)    drops <= drops + 1'b1;
    end

    // A beat dropped after the last one of the packet went in is not missed by anybody: the source
    // runs on until software stops it. Only drops in front of that count as losses.
    always_ff @(posedge aclk) begin
        gen_valid_q <= gen_valid && run;
        if (!aresetn || !run)               taken <= '0;
        else if (gen_valid_q && !dropped)   taken <= taken + 1'b1;
    end

    assign lost = dropped && (len == 0 || taken < len);

    axis_skid #(.WIDTH(64)) skid (
        .aclk, .aresetn(aresetn && run), .s_axis_tdata(fifo_data), .s_axis_tlast(fifo_last), .s_axis_tvalid(fifo_valid),
        .s_axis_tready(fifo_ready), .m_axis_tdata(skid_data), .m_axis_tlast(skid_last), .m_axis_tvalid(skid_valid),
        .m_axis_tready(skid_ready)
    );

    // ---------------------------------------------------------------- memory
    logic [31:0] awaddr;
    logic [7:0]  awlen, wstrb;
    logic [2:0]  awsize;
    logic [1:0]  awburst, bresp;
    logic [63:0] wdata;
    logic        awvalid, awready, wlast, wvalid, wready, bvalid, bready;

    s2mm_dma dma (
        .aclk, .aresetn,
        .s_axil_awaddr(m_awaddr[7:0]), .s_axil_awvalid(m_awvalid[1]), .s_axil_awready(m_awready[1]),
        .s_axil_wdata(m_wdata), .s_axil_wstrb(m_wstrb), .s_axil_wvalid(m_wvalid[1]), .s_axil_wready(m_wready[1]),
        .s_axil_bresp(m_bresp[3:2]), .s_axil_bvalid(m_bvalid[1]), .s_axil_bready(m_bready[1]),
        .s_axil_araddr(m_araddr[7:0]), .s_axil_arvalid(m_arvalid[1]), .s_axil_arready(m_arready[1]),
        .s_axil_rdata(m_rdata[63:32]), .s_axil_rresp(m_rresp[3:2]), .s_axil_rvalid(m_rvalid[1]), .s_axil_rready(m_rready[1]),
        .s_axis_tdata(skid_data), .s_axis_tlast(skid_last), .s_axis_tvalid(skid_valid), .s_axis_tready(skid_ready),
        .m_axi_awaddr(awaddr), .m_axi_awlen(awlen), .m_axi_awsize(awsize), .m_axi_awburst(awburst),
        .m_axi_awvalid(awvalid), .m_axi_awready(awready), .m_axi_wdata(wdata), .m_axi_wstrb(wstrb), .m_axi_wlast(wlast),
        .m_axi_wvalid(wvalid), .m_axi_wready(wready && !mem_busy), .m_axi_bresp(bresp), .m_axi_bvalid(bvalid),
        .m_axi_bready(bready), .irq
    );

    axi_mem ram (
        .aclk, .aresetn,
        .s_axi_awaddr(awaddr), .s_axi_awlen(awlen), .s_axi_awvalid(awvalid), .s_axi_awready(awready),
        .s_axi_wdata(wdata), .s_axi_wstrb(wstrb), .s_axi_wlast(wlast), .s_axi_wvalid(wvalid && !mem_busy),
        .s_axi_wready(wready), .s_axi_bresp(bresp), .s_axi_bvalid(bvalid), .s_axi_bready(bready),
        .s_axi_araddr, .s_axi_arlen, .s_axi_arvalid, .s_axi_arready, .s_axi_rdata, .s_axi_rresp, .s_axi_rlast,
        .s_axi_rvalid, .s_axi_rready
    );
endmodule
