-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Written by fd.py --write. Farrow branch filters: row p holds the taps that multiply mu**p.
-- Q2.16, fitted for delays of -0.5 to 0.5 samples up to 0.33 of the sample rate.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

package farrow_pkg is

  constant FARROW_N : positive := 12;
  constant FARROW_P : positive := 4;

  type coef_table is array(0 to FARROW_P, 0 to FARROW_N - 1) of integer;

  constant FARROW_C : coef_table :=
  (
    (
      0,
      0,
      0,
      1,
      -2,
      3,
      65533,
      3,
      -2,
      1,
      0,
      0
    ),
    (
      457,
      -2021,
      5753,
      -13219,
      27808,
      -65535,
      5387,
      55469,
      -19637,
      7533,
      -2460,
      529
    ),
    (
      -20,
      174,
      -823,
      3069,
      -11247,
      59684,
      -101660,
      59634,
      -11164,
      2979,
      -750,
      129
    ),
    (
      -627,
      2759,
      -7791,
      17547,
      -34550,
      39169,
      -7388,
      -25367,
      23345,
      -9750,
      3274,
      -713
    ),
    (
      26,
      -231,
      1083,
      -3947,
      13464,
      -30854,
      40898,
      -30787,
      13353,
      -3827,
      986,
      -172
    )
  );

end package farrow_pkg;
