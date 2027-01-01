-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_mulerr: fx_mul against exact arithmetic on 20,000 random pairs, in output steps.
-- F2 module 15, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;
use std.textio.all;

entity tb_mulerr is
end entity tb_mulerr;

architecture sim of tb_mulerr is

  constant PAIRS : positive := 20000;

  signal a : std_logic_vector(15 downto 0) := (others => '0');
  signal b : std_logic_vector(15 downto 0) := (others => '0');
  signal y : std_logic_vector(15 downto 0);

begin

  dut : entity work.fx_mul
    port map (
      a => a,
      b => b,
      y => y
    );

  process is

    variable seed1 : positive := 15;
    variable seed2 : positive := 2026;
    variable r     : real;
    variable ai    : integer;
    variable bi    : integer;
    variable err   : real;
    variable sum   : real     := 0.0;
    variable worst : real     := 0.0;

  begin

    for i in 1 to PAIRS loop

      uniform(seed1, seed2, r);
      ai    := integer(floor(r * 65536.0)) - 32768;
      uniform(seed1, seed2, r);
      bi    := integer(floor(r * 65536.0)) - 32768;
      a     <= std_logic_vector(to_signed(ai, 16));
      b     <= std_logic_vector(to_signed(bi, 16));
      wait for 1 ns;
      err   := real(to_integer(signed(y))) - real(ai) * real(bi) / 32768.0;
      sum   := sum + err;
      worst := realmax(worst, abs (err));

    end loop;

    write(output, to_string(PAIRS) & " random pairs, error in output steps (LSB)" & LF);
    write(output, "largest error  " & to_string(worst, 2) & LF);
    write(output, "average error  " & to_string(sum / real(PAIRS), 2) & LF);
    wait;

  end process;

end architecture sim;
