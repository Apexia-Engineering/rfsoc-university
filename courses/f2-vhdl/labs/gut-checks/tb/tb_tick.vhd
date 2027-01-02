-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_tick: prints when each tick arrives. F2 module 14, gut check.

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;

entity tb_tick is
end entity tb_tick;

architecture sim of tb_tick is

  signal clk  : std_logic := '0';
  signal rst  : std_logic := '1';
  signal tick : std_logic;
  signal done : boolean   := false;

begin

  dut : entity work.tick_gen
    generic map (
      DIVIDE => 100
    )
    port map (
      clk  => clk,
      rst  => rst,
      tick => tick
    );

  clk <= not clk after 5 ns when not done;
  rst <= '0' after 12 ns;

  process is
  begin

    for i in 1 to 4 loop

      wait until rising_edge(tick);
      write(output, "tick " & to_string(i) & " at " & to_string(now, ns) & LF);

    end loop;

    done <= true;
    wait;

  end process;

end architecture sim;
