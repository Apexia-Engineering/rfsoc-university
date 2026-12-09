-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_counter: self-checking VHDL testbench for counter, run with GHDL.
-- Prints PASS and ends cleanly, or stops at the first failed check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_counter is
end entity tb_counter;

architecture sim of tb_counter is

  constant WIDTH  : positive := 4;
  constant PERIOD : time     := 10 ns;

  signal clk   : std_logic := '0';
  signal rst   : std_logic := '1';
  signal en    : std_logic := '0';
  signal count : std_logic_vector(WIDTH - 1 downto 0);
  signal done  : boolean   := false;

begin

  dut : entity work.counter
    generic map (
      WIDTH => WIDTH
    )
    port map (
      clk   => clk,
      rst   => rst,
      en    => en,
      count => count
    );

  clk <= not clk after PERIOD / 2 when not done;

  stimulus : process

    variable expected : natural := 0;

  begin

    -- hold reset for two edges
    wait until rising_edge(clk);
    wait until rising_edge(clk);
    rst <= '0';
    wait until rising_edge(clk);
    wait for 1 ns;
    assert unsigned(count) = 0
      report "count should be 0 after reset" severity failure;

    -- count past the wrap point
    en <= '1';

    for i in 1 to 2 ** WIDTH + 2 loop

      wait until rising_edge(clk);
      wait for 1 ns;
      expected := i mod 2 ** WIDTH;
      assert to_integer(unsigned(count)) = expected
        report "count = " & integer'image(to_integer(unsigned(count))) &
               ", expected " & integer'image(expected)
        severity failure;

    end loop;

    -- enable low holds the value
    en <= '0';
    wait until rising_edge(clk);
    wait until rising_edge(clk);
    wait for 1 ns;
    assert to_integer(unsigned(count)) = expected
      report "count changed while en = '0'" severity failure;

    report "tb_counter PASS" severity note;
    done <= true;
    wait;

  end process stimulus;

end architecture sim;
