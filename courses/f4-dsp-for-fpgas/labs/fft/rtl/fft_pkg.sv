// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// fft_pkg: written by fft_model.py. exp(-2j*pi*k/64) for k = 0 to 31, 18-bit signed with 16
// fraction bits. Entry k is TW_RE[18*k +: 18]; a shorter block uses every 2nd, 4th ... entry.
package fft_pkg;
  localparam int TW_N = 32;
  localparam logic [18*TW_N-1:0] TW_RE = {
    18'h3013C, 18'h304EB, 18'h30B06, 18'h3137D, 18'h31E3A, 18'h32B25, 18'h33A1C, 18'h34AFB,
    18'h35D98, 18'h371C6, 18'h38753, 18'h39E08, 18'h3B5B0, 18'h3CE0F, 18'h3E6E8, 18'h00000,
    18'h01918, 18'h031F1, 18'h04A50, 18'h061F8, 18'h078AD, 18'h08E3A, 18'h0A268, 18'h0B505,
    18'h0C5E4, 18'h0D4DB, 18'h0E1C6, 18'h0EC83, 18'h0F4FA, 18'h0FB15, 18'h0FEC4, 18'h10000
  };
  localparam logic [18*TW_N-1:0] TW_IM = {
    18'h3E6E8, 18'h3CE0F, 18'h3B5B0, 18'h39E08, 18'h38753, 18'h371C6, 18'h35D98, 18'h34AFB,
    18'h33A1C, 18'h32B25, 18'h31E3A, 18'h3137D, 18'h30B06, 18'h304EB, 18'h3013C, 18'h30000,
    18'h3013C, 18'h304EB, 18'h30B06, 18'h3137D, 18'h31E3A, 18'h32B25, 18'h33A1C, 18'h34AFB,
    18'h35D98, 18'h371C6, 18'h38753, 18'h39E08, 18'h3B5B0, 18'h3CE0F, 18'h3E6E8, 18'h00000
  };
endpackage
