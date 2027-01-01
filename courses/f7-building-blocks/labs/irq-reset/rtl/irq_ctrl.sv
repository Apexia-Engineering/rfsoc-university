// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Collects four events into one interrupt line for the processor.
//   0x00 PENDING  one bit per event, set on its rising edge; write 1 to clear
//   0x04 ENABLE   which pending bits drive irq
// irq must be a level that stays high for as long as an enabled bit is pending.
// In this version it is a pulse of one clock, and nothing remembers the event.
module irq_ctrl (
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

    input  logic [3:0]  event_in,          // in the aclk domain; a pulse of one clock is enough
    output logic        irq
);
    logic        wr_en, rd_en, wr_err, rd_err;
    logic [7:0]  wr_addr, rd_addr;
    logic [31:0] wr_data, rd_data;
    logic [3:0]  wr_strb;
    logic [3:0]  pending, enable, event_q, rise, clear;

    axil_bus #(.ADDR_W(8)) bus (.*);

    wire unused = &{1'b0, wr_strb, rd_en, wr_data[31:4], rd_addr[1:0]};

    assign wr_err  = |wr_addr[7:3];            // only 0x00 and 0x04 exist
    assign rd_err  = |rd_addr[7:3];
    assign rd_data = {28'b0, rd_addr[2] ? enable : pending};
    assign rise    = event_in & ~event_q;
    assign clear   = (wr_en && wr_addr == 8'h00) ? wr_data[3:0] : 4'b0;

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            event_q <= '0;
            pending <= '0;
            enable  <= '0;
            irq     <= 1'b0;
        end else begin
            event_q <= event_in;
            // Your code, three lines:
            //   pending: set a bit when its event rises, clear it when software writes 1 to it.
            //            If both happen in the same clock, the event must win.
            //   enable:  takes wr_data[3:0] on a write to 0x04.
            //   irq:     high while any enabled bit is pending, not only when it arrives.
            irq <= rise != 0;
        end
    end
endmodule
