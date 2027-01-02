// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// tb_order: the same two lines of hardware, written in both orders. They are the same circuit,
// and this testbench compares them on every one of the 65,536 input pairs to prove it.

`timescale 1ns / 1ps

module forwards (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] half
);
  logic [8:0] total;
  assign total = a + b;
  assign half  = total[8:1];
endmodule

module backwards (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] half
);
  logic [8:0] total;
  assign half  = total[8:1];
  assign total = a + b;
endmodule

module tb_order;

  logic [7:0] a, b, y1, y2;
  int differ = 0;

  forwards u_fwd (.a(a), .b(b), .half(y1));
  backwards u_bwd (.a(a), .b(b), .half(y2));

  initial begin
    for (int i = 0; i < 65536; i++) begin
      {a, b} = i[15:0];
      #1;
      if (y1 !== y2 || int'(y1) != (int'(a) + int'(b)) / 2) differ++;
    end
    if (differ == 0) $display("tb_order PASS: 65536 input pairs, no difference");
    else $display("tb_order FAIL: %0d input pairs differ", differ);
    $finish;
  end

endmodule
