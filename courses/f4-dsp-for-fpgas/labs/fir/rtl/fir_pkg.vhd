-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_pkg: written by coeffs.py. Each coefficient is a signed 16-bit number that
-- stands for its value divided by 2**15.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package fir_pkg is

  constant N     : positive := 16; -- taps
  constant OUT_W : positive := 32; -- wide enough for the worst input there is

  type int_array is array(natural range <>) of integer;

  type sample_array is array(natural range <>) of signed(15 downto 0);

  type pre_array is array(natural range <>) of signed(16 downto 0);

  type prod_array is array(natural range <>) of signed(32 downto 0);

  type sum_array is array(natural range <>) of signed(OUT_W - 1 downto 0);

  constant H : int_array(0 to N - 1) :=
  (
    300,
    406,
    -230,
    -1400,
    -1439,
    1411,
    6592,
    10813,
    10813,
    6592,
    1411,
    -1439,
    -1400,
    -230,
    406,
    300
  );

end package fir_pkg;
