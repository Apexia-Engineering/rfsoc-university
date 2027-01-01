// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Written by make_vectors.py from formats.py. Change the taps there, not here.
package fir_coefs_pkg;
  localparam int N_TAPS = 31;
  localparam int H_BITS = 16;
  localparam int SHIFT  = 17;
  localparam int ACC_BITS = 34;

  function automatic logic signed [H_BITS-1:0] coef(input int k);
    case (k)
       0: coef = -16'sd212;
       1: coef = -16'sd243;
       2: coef = -16'sd142;
       3: coef =  16'sd215;
       4: coef =  16'sd799;
       5: coef =  16'sd1233;
       6: coef =  16'sd891;
       7: coef = -16'sd640;
       8: coef = -16'sd2967;
       9: coef = -16'sd4671;
      10: coef = -16'sd3786;
      11: coef =  16'sd1111;
      12: coef =  16'sd9798;
      13: coef =  16'sd20040;
      14: coef =  16'sd28342;
      15: coef =  16'sd31534;
      16: coef =  16'sd28342;
      17: coef =  16'sd20040;
      18: coef =  16'sd9798;
      19: coef =  16'sd1111;
      20: coef = -16'sd3786;
      21: coef = -16'sd4671;
      22: coef = -16'sd2967;
      23: coef = -16'sd640;
      24: coef =  16'sd891;
      25: coef =  16'sd1233;
      26: coef =  16'sd799;
      27: coef =  16'sd215;
      28: coef = -16'sd142;
      29: coef = -16'sd243;
      30: coef = -16'sd212;
      default: coef = 16'sd0;
    endcase
  endfunction
endpackage
