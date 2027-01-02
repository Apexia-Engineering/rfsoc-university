-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_ties: products of fx_mul that land exactly between two output steps.
-- F2 module 15, gut check. b is 0.5, so the exact product is a / 2 steps.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_ties is
end entity tb_ties;

architecture sim of tb_ties is

  signal a : std_logic_vector(15 downto 0) := (others => '0');
  signal b : std_logic_vector(15 downto 0) := std_logic_vector(to_signed(16384, 16));
  signal y : std_logic_vector(15 downto 0);

begin

  dut : entity work.fx_mul
    port map (
      a => a,
      b => b,
      y => y
    );

  process is
  begin

    write(output, "exact product  fx_mul" & LF);

    for i in 0 to 4 loop

      a <= std_logic_vector(to_signed(2 * i + 1, 16));
      wait for 10 ns;
      write(output, justify(to_string(i), right, 9) & ".5" & justify(to_string(to_integer(signed(y))), right, 10) & LF);

    end loop;

    wait;

  end process;

end architecture sim;
