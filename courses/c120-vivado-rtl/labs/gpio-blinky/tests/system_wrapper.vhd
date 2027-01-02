-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A stand-in for the block design: a clock, a reset, and registers the test can write and read.

library ieee;
  use ieee.std_logic_1164.all;

entity system_wrapper is
  port (
    clk    : out   std_logic;
    resetn : out   std_logic;
    ctrl   : out   std_logic_vector(31 downto 0);
    status : in    std_logic_vector(31 downto 0)
  );
end entity system_wrapper;

architecture sim of system_wrapper is

  signal clk_i : std_logic := '0';

begin

  clk_i  <= not clk_i after 5 ns;
  clk    <= clk_i;
  resetn <= '0', '1' after 52 ns;
  ctrl   <= x"0000FF05", x"0000000F" after 500 ns;

  watch : process
  begin

    wait for 480 ns;
    assert status(7 downto 0) = x"A3"
      report "the switches and buttons did not reach the status register"
      severity failure;
    wait;

  end process watch;

end architecture sim;
