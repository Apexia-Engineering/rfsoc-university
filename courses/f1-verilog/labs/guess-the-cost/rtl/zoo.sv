// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// zoo: one-line circuits to weigh. Guess how many LUTs each needs, then run `make score`.
// Every module here is combinational, so every one has 0 flip-flops.

module mux2_8bit (input logic sel, input logic [7:0] a, b, output logic [7:0] y);
  assign y = sel ? a : b;
endmodule

module mux4_8bit (input logic [1:0] sel, input logic [7:0] a, b, c, d, output logic [7:0] y);
  always_comb begin
    case (sel)
      2'd0: y = a;
      2'd1: y = b;
      2'd2: y = c;
      default: y = d;
    endcase
  end
endmodule

module add_8bit (input logic [7:0] a, b, output logic [8:0] y);
  assign y = a + b;
endmodule

module add_32bit (input logic [31:0] a, b, output logic [31:0] y);
  assign y = a + b;
endmodule

module equals_868 (input logic [31:0] a, output logic y);
  assign y = a == 32'd868;
endmodule

module greater_16bit (input logic [15:0] a, b, output logic y);
  assign y = a > b;
endmodule

module times_8 (input logic [15:0] a, output logic [18:0] y);
  assign y = {a, 3'b000};
endmodule

module shift_any (input logic [15:0] a, input logic [3:0] n, output logic [15:0] y);
  assign y = a << n;
endmodule

module add_or_sub_v1 (input logic [7:0] a, b, input logic sub, output logic [8:0] y);
  assign y = sub ? a - b : a + b;
endmodule

module add_or_sub_v2 (input logic [7:0] a, b, input logic sub, output logic [8:0] y);
  // a - b is a + ~b + 1, so one adder can do both jobs
  assign y = {1'b0, a} + ({1'b0, b} ^ {9{sub}}) + {8'b0, sub};
endmodule

module remainder_by_10 (input logic [7:0] a, output logic [3:0] y);
  assign y = 4'(a % 8'd10);
endmodule

module divide_8bit (input logic [7:0] a, b, output logic [7:0] y);
  assign y = a / b;
endmodule
