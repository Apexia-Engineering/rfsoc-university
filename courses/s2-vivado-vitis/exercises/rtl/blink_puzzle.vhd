-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The blinky of module 11 with a "second" of only 8 clocks, for the timing puzzle.

library ieee;
  use ieee.std_logic_1164.all;

entity blink_puzzle is
  port (
    clk   : in    std_logic;
    rst_n : in    std_logic;
    led0  : out   std_logic;
    led2  : out   std_logic
  );
end entity blink_puzzle;

architecture rtl of blink_puzzle is

  signal led : std_logic_vector(3 downto 0);

begin

  dut : entity work.blinky
    generic map (
      CLK_HZ => 8
    )
    port map (
      clk   => clk,
      rst_n => rst_n,
      led   => led
    );

  led0 <= led(0);
  led2 <= led(2);

end architecture rtl;
