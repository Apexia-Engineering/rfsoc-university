// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Five registers behind an AXI4-Lite interface.
//   0x00 ID      read only
//   0x04 CTRL    read and write, drives ctrl
//   0x08 LEN     read and write, drives len
//   0x0C STATUS  one sticky bit per event input; write 1 to a bit to clear it
//   0x10 COUNT   read only, shows count_in
// Any other address answers SLVERR and changes nothing.
module axil_regs #(
    parameter int ADDR_W = 8,
    parameter int ID     = 32'h46375247   // "F7RG"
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

    output logic [31:0]       ctrl,
    output logic [31:0]       len,
    input  logic [3:0]        event_in,
    input  logic [31:0]       count_in
);
    localparam logic [1:0] OKAY = 2'b00, SLVERR = 2'b10;

    logic live;                            // 0 in reset, so no ready is high then
    always_ff @(posedge aclk) live <= aresetn;

    // AXI4-Lite moves whole words, so the two low address bits carry nothing here.
    wire unused = &{1'b0, s_axil_awaddr[1:0], s_axil_araddr[1:0]};

    // ---------------------------------------------------------------- write
    // The address and the data arrive on separate channels, in either order.
    // Each has its own place to wait until the other one is here.
    logic              aw_full, w_full;
    logic [ADDR_W-3:0] aw_word;            // the register number, address / 4
    logic [31:0]       w_data;
    logic [3:0]        w_strb;
    logic              do_write, aw_hit;
    logic [3:0]        status, status_clear;

    assign s_axil_awready = live && !aw_full;
    assign s_axil_wready  = live && !w_full;
    assign do_write       = aw_full && w_full && (!s_axil_bvalid || s_axil_bready);
    assign aw_hit         = aw_word <= 4;
    assign status_clear   = (do_write && aw_word == 3 && w_strb[0]) ? w_data[3:0] : 4'b0;

    // Replace only the bytes whose strobe is 1.
    function automatic logic [31:0] merge(input logic [31:0] old, input logic [31:0] data, input logic [3:0] strb);
        merge = {strb[3] ? data[31:24] : old[31:24],
                 strb[2] ? data[23:16] : old[23:16],
                 strb[1] ? data[15:8]  : old[15:8],
                 strb[0] ? data[7:0]   : old[7:0]};
    endfunction

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            aw_full       <= 1'b0;
            w_full        <= 1'b0;
            s_axil_bvalid <= 1'b0;
            ctrl          <= '0;
            len           <= '0;
            status        <= '0;
        end else begin
            if (s_axil_awvalid && s_axil_awready) begin
                aw_full <= 1'b1;
                aw_word <= s_axil_awaddr[ADDR_W-1:2];
            end
            if (s_axil_wvalid && s_axil_wready) begin
                w_full <= 1'b1;
                w_data <= s_axil_wdata;
                w_strb <= s_axil_wstrb;
            end

            if (s_axil_bready) s_axil_bvalid <= 1'b0;
            if (do_write) begin
                aw_full       <= 1'b0;
                w_full        <= 1'b0;
                s_axil_bvalid <= 1'b1;
                s_axil_bresp  <= aw_hit ? OKAY : SLVERR;
                case (aw_word)
                    1: ctrl <= merge(ctrl, w_data, w_strb);
                    2: len  <= merge(len, w_data, w_strb);
                    default: ;
                endcase
            end

            // An event in the same clock as a clear wins, so no event is ever lost.
            status <= (status & ~status_clear) | event_in;
        end
    end

    // ---------------------------------------------------------------- read
    assign s_axil_arready = live && (!s_axil_rvalid || s_axil_rready);

    always_ff @(posedge aclk) begin
        if (!aresetn) begin
            s_axil_rvalid <= 1'b0;
        end else if (s_axil_arready) begin
            s_axil_rvalid <= s_axil_arvalid;
            if (s_axil_arvalid) begin
                s_axil_rresp <= OKAY;
                case (s_axil_araddr[ADDR_W-1:2])
                    0: s_axil_rdata <= ID;
                    1: s_axil_rdata <= ctrl;
                    2: s_axil_rdata <= len;
                    3: s_axil_rdata <= {28'b0, status};
                    4: s_axil_rdata <= count_in;
                    default: begin
                        s_axil_rdata <= '0;
                        s_axil_rresp <= SLVERR;
                    end
                endcase
            end
        end
    end
endmodule
