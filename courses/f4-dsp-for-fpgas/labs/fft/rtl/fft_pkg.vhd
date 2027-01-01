-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fft_pkg: written by fft_model.py. exp(-2j*pi*k/64) for k = 0 to 31, 18-bit signed with 16
-- fraction bits. A shorter block uses every 2nd, 4th ... entry.

package fft_pkg is

  constant TW_N : positive := 32;

  type int_array is array(natural range <>) of integer;

  constant TW_RE : int_array(0 to TW_N - 1) :=
  (
    65536,
    65220,
    64277,
    62714,
    60547,
    57798,
    54491,
    50660,
    46341,
    41576,
    36410,
    30893,
    25080,
    19024,
    12785,
    6424,
    0,
    -6424,
    -12785,
    -19024,
    -25080,
    -30893,
    -36410,
    -41576,
    -46341,
    -50660,
    -54491,
    -57798,
    -60547,
    -62714,
    -64277,
    -65220
  );

  constant TW_IM : int_array(0 to TW_N - 1) :=
  (
    0,
    -6424,
    -12785,
    -19024,
    -25080,
    -30893,
    -36410,
    -41576,
    -46341,
    -50660,
    -54491,
    -57798,
    -60547,
    -62714,
    -64277,
    -65220,
    -65536,
    -65220,
    -64277,
    -62714,
    -60547,
    -57798,
    -54491,
    -50660,
    -46341,
    -41576,
    -36410,
    -30893,
    -25080,
    -19024,
    -12785,
    -6424
  );

end package fft_pkg;
