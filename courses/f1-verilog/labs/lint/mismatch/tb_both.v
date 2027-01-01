// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// The same inputs into the code (both) and into the gates made from it (both_gates).

`timescale 1ns / 1ps

module tb_both;

  reg  a = 0, b = 0;
  wire y_rtl, y_gates;

  both rtl (.a(a), .b(b), .y(y_rtl));
  both_gates gates (.a(a), .b(b), .y(y_gates));

  task show;
    begin
      #1 $display("%b %b |   %b        %b", a, b, y_rtl, y_gates);
    end
  endtask

  initial begin
    $display("a b | your code  the gates");
    a = 1; show;
    b = 1; show;
    a = 0; show;
    a = 1; show;
    b = 0; show;
    $finish;
  end

endmodule
