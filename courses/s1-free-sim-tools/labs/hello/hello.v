// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The smallest Verilog design that proves Icarus Verilog and Verilator can build and run.
module hello;
  initial begin
    $display("Verilog works");
    $finish;
  end
endmodule
