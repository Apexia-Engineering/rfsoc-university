-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- Written by make_vectors.py from formats.py. Change the taps there, not here.

package fir_coefs_pkg is

  constant N_TAPS   : integer := 31;
  constant H_BITS   : integer := 16;
  constant SHIFT    : integer := 17;
  constant ACC_BITS : integer := 34;

  type coef_array_t is array(0 to N_TAPS - 1) of integer range -32768 to 32767;

  constant COEF : coef_array_t :=
  (
    0  => -212,
    1  => -243,
    2  => -142,
    3  => 215,
    4  => 799,
    5  => 1233,
    6  => 891,
    7  => -640,
    8  => -2967,
    9  => -4671,
    10 => -3786,
    11 => 1111,
    12 => 9798,
    13 => 20040,
    14 => 28342,
    15 => 31534,
    16 => 28342,
    17 => 20040,
    18 => 9798,
    19 => 1111,
    20 => -3786,
    21 => -4671,
    22 => -2967,
    23 => -640,
    24 => 891,
    25 => 1233,
    26 => 799,
    27 => 215,
    28 => -142,
    29 => -243,
    30 => -212
  );

end package fir_coefs_pkg;
