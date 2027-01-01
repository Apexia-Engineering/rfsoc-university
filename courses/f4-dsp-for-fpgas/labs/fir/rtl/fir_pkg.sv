// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fir_pkg: written by coeffs.py. Coefficient k is H[16*k +: 16], a signed 16-bit
// number that stands for its value divided by 2**15.
package fir_pkg;
  localparam int N = 16;        // taps
  localparam int OUT_W = 32;    // wide enough for the worst input there is
  localparam logic [16*N-1:0] H = {16'h012C, 16'h0196, 16'hFF1A, 16'hFA88, 16'hFA61, 16'h0583, 16'h19C0, 16'h2A3D, 16'h2A3D, 16'h19C0, 16'h0583, 16'hFA61, 16'hFA88, 16'hFF1A, 16'h0196, 16'h012C};
endpackage
