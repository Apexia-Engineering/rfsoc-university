-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_seq: 2,000 random bits into seq_detect, counting the cycles with found high.
-- F2 module 9, gut check. uniform is ieee.math_real's random number generator.

library ieee;
use ieee.std_logic_1164.all;
use ieee.math_real.all;
use std.textio.all;

entity tb_seq is
end entity tb_seq;

architecture sim of tb_seq is

  constant BITS : positive := 2000;

  signal clk   : std_logic := '0';
  signal rst   : std_logic := '1';
  signal din   : std_logic := '0';
  signal found : std_logic;
  signal done  : boolean   := false;

begin

  dut : entity work.seq_detect
    port map (
      clk   => clk,
      rst   => rst,
      din   => din,
      found => found
    );

  clk <= not clk after 5 ns when not done;

  process is

    variable seed1 : positive := 9;
    variable seed2 : positive := 2026;
    variable r     : real;
    variable hits  : natural  := 0;

  begin

    wait until falling_edge(clk);
    rst <= '0';

    for i in 1 to BITS loop

      uniform(seed1, seed2, r);
      din  <= '1' when r < 0.5 else '0';
      wait until falling_edge(clk);
      hits := hits + 1 when found = '1' else hits;

    end loop;

    write(output, to_string(BITS) & " random bits, found went high " & to_string(hits) & " times" & LF);
    done <= true;
    wait;

  end process;

end architecture sim;
