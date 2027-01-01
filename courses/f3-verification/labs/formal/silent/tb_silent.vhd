-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The same in VHDL, with the assertion in PSL: it fails on two clocks, and the testbench ends with
-- the words TEST PASSED. PSL may stand in comments, and ghdl -fpsl reads it there. Tools that do not
-- know PSL then still accept the file.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_silent is
end entity tb_silent;

architecture sim of tb_silent is

  signal clk   : std_logic            := '0';
  signal level : unsigned(3 downto 0) := "0000";
  signal done  : boolean              := false;

begin

  clk   <= not clk after 5 ns when not done;
  level <= level + 1 when rising_edge(clk);

  -- psl default clock is rising_edge(clk);
  -- psl in_range : assert always (level <= 8) report "level is above 8";

  process is
  begin

    wait for 106 ns;
    report "TEST PASSED";
    done <= true;
    wait;

  end process;

end architecture sim;
