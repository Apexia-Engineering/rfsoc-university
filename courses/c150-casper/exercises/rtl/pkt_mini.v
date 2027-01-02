// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A packetizer with everything left out but the timing. `go` says that a packet's worth of samples
// is waiting. The packet is four words: a header, then three words of data.
module pkt_mini (
    input  wire clk,
    input  wire rst,
    input  wire go,
    output wire tx_valid,
    output wire tx_end_of_frame
);
    reg [2:0] left;             // words still to send

    always @(posedge clk) begin
        if (rst)
            left <= 3'd0;
        else if (left != 3'd0)
            left <= left - 3'd1;
        else if (go)
            left <= 3'd4;
    end

    assign tx_valid        = (left != 3'd0);
    assign tx_end_of_frame = (left == 3'd1);
endmodule
