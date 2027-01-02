// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same grants into the code (pick) and into the gates made from it (pick_gates).

module tb_pick;

  logic [1:0] grant;
  logic [7:0] y_rtl, y_gates;

  pick rtl (.grant, .a(8'd10), .b(8'd20), .y(y_rtl));
  pick_gates gates (.grant, .a(8'd10), .b(8'd20), .y(y_gates));

  initial begin
    $display("grant | your code  the gates");
    grant = 2'b01;
    #1 $display("  %b  |   %0d         %0d", grant, y_rtl, y_gates);
    grant = 2'b10;
    #1 $display("  %b  |   %0d         %0d", grant, y_rtl, y_gates);
    grant = 2'b11;
    #1 $display("  %b  |   %0d         %0d", grant, y_rtl, y_gates);
    $finish;
  end

endmodule
