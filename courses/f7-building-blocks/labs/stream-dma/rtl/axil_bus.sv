// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The AXI4-Lite side of a register block, turned into a simple bus.
// wr_en is high for one clock per write, rd_en for one clock per read. The
// registers answer in that same clock: rd_data, and wr_err or rd_err for an
// address they do not have. Byte strobes are passed on as wr_strb.
module axil_bus #(
    parameter int ADDR_W = 8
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

    output logic              wr_en,
    output logic [ADDR_W-1:0] wr_addr,
    output logic [31:0]       wr_data,
    output logic [3:0]        wr_strb,
    input  logic              wr_err,
    output logic              rd_en,
    output logic [ADDR_W-1:0] rd_addr,
    input  logic [31:0]       rd_data,
    input  logic              rd_err
);
    localparam logic [1:0] OKAY = 2'b00, SLVERR = 2'b10;

    logic live, aw_full, w_full;

    assign s_axil_awready = live && !aw_full;
    assign s_axil_wready  = live && !w_full;
    assign wr_en          = aw_full && w_full && (!s_axil_bvalid || s_axil_bready);
    assign s_axil_arready = live && (!s_axil_rvalid || s_axil_rready);
    assign rd_en          = s_axil_arvalid && s_axil_arready;
    assign rd_addr        = s_axil_araddr;

    always_ff @(posedge aclk) begin
        live <= aresetn;
        if (!aresetn) begin
            aw_full       <= 1'b0;
            w_full        <= 1'b0;
            s_axil_bvalid <= 1'b0;
            s_axil_rvalid <= 1'b0;
        end else begin
            if (s_axil_awvalid && s_axil_awready) begin
                aw_full <= 1'b1;
                wr_addr <= s_axil_awaddr;
            end
            if (s_axil_wvalid && s_axil_wready) begin
                w_full  <= 1'b1;
                wr_data <= s_axil_wdata;
                wr_strb <= s_axil_wstrb;
            end
            if (s_axil_bready) s_axil_bvalid <= 1'b0;
            if (wr_en) begin
                aw_full       <= 1'b0;
                w_full        <= 1'b0;
                s_axil_bvalid <= 1'b1;
                s_axil_bresp  <= wr_err ? SLVERR : OKAY;
            end
            if (s_axil_arready) s_axil_rvalid <= s_axil_arvalid;
            if (rd_en) begin
                s_axil_rdata <= rd_data;
                s_axil_rresp <= rd_err ? SLVERR : OKAY;
            end
        end
    end
endmodule
