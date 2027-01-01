// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Print what each side of fifo_async believes the level to be, beside the true level.
// RFSoC University, F7 module 7.
//   iverilog -g2012 -o build/two_views tb/two_views.sv rtl/fifo_async.sv && build/two_views
`timescale 1ns / 1ps

module two_views;
  localparam int AW = 4;
  logic wr_clk = 0, rd_clk = 0, wr_en = 0, rd_en = 0, full, empty;
  logic [15:0] din = 0, dout;
  fifo_async #(.WIDTH(16), .ADDR_WIDTH(AW)) dut (.*);

  always #2.0 wr_clk = ~wr_clk;   // 250 MHz
  always #2.6 rd_clk = ~rd_clk;   // about 192 MHz

  function automatic logic [AW:0] bin(input logic [AW:0] g);
    for (int i = AW; i >= 0; i--) bin[i] = ^(g >> i);
  endfunction

  always @(negedge wr_clk) begin
    wr_en <= !full && ($time < 30 || $time > 62);
    din   <= din + 1;
  end
  always @(negedge rd_clk) rd_en <= ($time > 24);

  initial begin
    $display(" time   writer thinks   reader thinks   really inside");
    for (int k = 0; k < 14; k++) begin
      #6.001 $display("%3.0f ns %15d %15d %15d", $realtime, 5'(dut.wbin - bin(dut.rgray_w2)),
                      5'(bin(dut.wgray_r2) - dut.rbin), 5'(dut.wbin - dut.rbin));
    end
    $finish;
  end
endmodule
