-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_updown: a testbench for updown. RFSoC University, F2 module 13.
--
-- Your turn. This testbench runs the counter but checks nothing, so it
-- "passes" every broken counter too. make test grades it against the good
-- counter and four broken ones. Add assert statements (and the stimulus they
-- need) until it passes the good counter and fails every broken one.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_updown is
end entity tb_updown;

architecture sim of tb_updown is

  constant PERIOD : time := 10 ns;

  signal clk   : std_logic := '0';
  signal rst   : std_logic := '0';
  signal en    : std_logic := '0';
  signal up    : std_logic := '0';
  signal count : unsigned(3 downto 0);
  signal done  : boolean   := false;

begin

  dut : entity work.updown
    port map (
      clk   => clk,
      rst   => rst,
      en    => en,
      up    => up,
      count => count
    );

  clk <= not clk after PERIOD / 2 when not done;

  stimulus : process is
  begin

    wait until falling_edge(clk);
    rst <= '1';
    wait until falling_edge(clk);
    rst <= '0';
    en  <= '1';
    up  <= '1';

    for i in 1 to 5 loop

      wait until falling_edge(clk);
      report "count = " & integer'image(to_integer(count));

    end loop;

    -- TODO: check count with assert, not just report it, and cover every rule
    -- of the specification at the top of dut/updown.vhd.

    report "tb_updown done";
    done <= true;
    wait;

  end process stimulus;

end architecture sim;
