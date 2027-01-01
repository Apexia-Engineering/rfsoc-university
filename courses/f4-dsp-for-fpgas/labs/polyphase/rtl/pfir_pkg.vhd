-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- pfir_pkg: written by polyphase.py. Each coefficient is a signed 16-bit number that
-- stands for its value divided by 2**15.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package pfir_pkg is

  constant TAPS  : positive := 64;
  constant OUT_W : positive := 32;

  type int_array is array(natural range <>) of integer;

  constant H : int_array(0 to TAPS - 1) :=
  (
    -25,
    -32,
    -27,
    0,
    42,
    75,
    70,
    13,
    -75,
    -145,
    -139,
    -34,
    132,
    264,
    261,
    81,
    -209,
    -446,
    -455,
    -161,
    333,
    758,
    809,
    327,
    -552,
    -1390,
    -1609,
    -764,
    1200,
    3842,
    6359,
    7892,
    7892,
    6359,
    3842,
    1200,
    -764,
    -1609,
    -1390,
    -552,
    327,
    809,
    758,
    333,
    -161,
    -455,
    -446,
    -209,
    81,
    261,
    264,
    132,
    -34,
    -139,
    -145,
    -75,
    13,
    70,
    75,
    42,
    0,
    -27,
    -32,
    -25
  );

end package pfir_pkg;
