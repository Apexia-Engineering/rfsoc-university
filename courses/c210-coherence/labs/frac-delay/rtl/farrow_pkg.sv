// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Written by fd.py --write. Farrow branch filters: row p holds the taps that multiply mu**p.
// Q2.16, fitted for delays of -0.5 to 0.5 samples up to 0.33 of the sample rate.
// Packed with row 0, tap 0 in the top bits: coefficient (p, k) is C[((P - p) * N + N - 1 - k) * 18 +: 18].
package farrow_pkg;
  localparam int N = 12;
  localparam int P = 4;
  localparam logic [(P+1)*N*18-1:0] C = {
      18'sd0, 18'sd0, 18'sd0, 18'sd1, -18'sd2, 18'sd3, 18'sd65533, 18'sd3, -18'sd2, 18'sd1, 18'sd0, 18'sd0,
      18'sd457, -18'sd2021, 18'sd5753, -18'sd13219, 18'sd27808, -18'sd65535, 18'sd5387, 18'sd55469, -18'sd19637, 18'sd7533, -18'sd2460, 18'sd529,
      -18'sd20, 18'sd174, -18'sd823, 18'sd3069, -18'sd11247, 18'sd59684, -18'sd101660, 18'sd59634, -18'sd11164, 18'sd2979, -18'sd750, 18'sd129,
      -18'sd627, 18'sd2759, -18'sd7791, 18'sd17547, -18'sd34550, 18'sd39169, -18'sd7388, -18'sd25367, 18'sd23345, -18'sd9750, 18'sd3274, -18'sd713,
      18'sd26, -18'sd231, 18'sd1083, -18'sd3947, 18'sd13464, -18'sd30854, 18'sd40898, -18'sd30787, 18'sd13353, -18'sd3827, 18'sd986, -18'sd172
  };
endpackage
