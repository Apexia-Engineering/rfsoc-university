-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_delay: one pulse into a delay line, sampled once per cycle. F2 module 12, gut check.
-- Cycle k runs from rising edge k to rising edge k + 1, as in the timing puzzles.

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;

entity tb_delay is
end entity tb_delay;

architecture sim of tb_delay is

  signal clk  : std_logic := '0';
  signal din  : std_logic := '0';
  signal dout : std_logic;

begin

  dut : entity work.var_delay
    port map (
      clk  => clk,
      din  => din,
      dout => dout
    );

  process is

    variable d_row : string(1 to 19) := (others => ' ');
    variable q_row : string(1 to 19) := (others => ' ');

  begin

    for k in 0 to 9 loop

      clk              <= '1';
      wait for 1 ns;
      din              <= '1' when k = 2 else '0';
      wait for 4 ns;
      clk              <= '0';
      d_row(2 * k + 1) := to_string(din)(1);
      q_row(2 * k + 1) := to_string(dout)(1);
      wait for 5 ns;

    end loop;

    write(output, "cycle  0 1 2 3 4 5 6 7 8 9" & LF);
    write(output, "din    " & d_row & LF);
    write(output, "dout   " & q_row & LF);
    wait;

  end process;

end architecture sim;
