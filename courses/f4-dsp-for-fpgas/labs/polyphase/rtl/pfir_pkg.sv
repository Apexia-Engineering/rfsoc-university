// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// pfir_pkg: written by polyphase.py. Coefficient k is H[16*k +: 16], a signed 16-bit
// number that stands for its value divided by 2**15.
package pfir_pkg;
  localparam int TAPS = 64;
  localparam int OUT_W = 32;
  localparam logic [16*TAPS-1:0] H = {
    16'hFFE7, 16'hFFE0, 16'hFFE5, 16'h0000, 16'h002A, 16'h004B, 16'h0046, 16'h000D,
    16'hFFB5, 16'hFF6F, 16'hFF75, 16'hFFDE, 16'h0084, 16'h0108, 16'h0105, 16'h0051,
    16'hFF2F, 16'hFE42, 16'hFE39, 16'hFF5F, 16'h014D, 16'h02F6, 16'h0329, 16'h0147,
    16'hFDD8, 16'hFA92, 16'hF9B7, 16'hFD04, 16'h04B0, 16'h0F02, 16'h18D7, 16'h1ED4,
    16'h1ED4, 16'h18D7, 16'h0F02, 16'h04B0, 16'hFD04, 16'hF9B7, 16'hFA92, 16'hFDD8,
    16'h0147, 16'h0329, 16'h02F6, 16'h014D, 16'hFF5F, 16'hFE39, 16'hFE42, 16'hFF2F,
    16'h0051, 16'h0105, 16'h0108, 16'h0084, 16'hFFDE, 16'hFF75, 16'hFF6F, 16'hFFB5,
    16'h000D, 16'h0046, 16'h004B, 16'h002A, 16'h0000, 16'hFFE5, 16'hFFE0, 16'hFFE7
  };
endpackage
