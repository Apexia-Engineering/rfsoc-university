-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- Two boards, each with its own clock, SYSREF and trigger cable. The testbench drives the cables.

library ieee;
use ieee.std_logic_1164.all;

entity two_boards is
  port (
    clk_a    : in    std_logic;
    clk_b    : in    std_logic;
    rst      : in    std_logic;
    sysref_a : in    std_logic;
    sysref_b : in    std_logic;
    trig_a   : in    std_logic;
    trig_b   : in    std_logic;
    start_a  : out   std_logic;
    start_b  : out   std_logic;
    waited_a : out   std_logic_vector(7 downto 0);
    waited_b : out   std_logic_vector(7 downto 0)
  );
end entity two_boards;

architecture sim of two_boards is

begin

  board_a : entity work.sysref_trigger
    port map (
      clk        => clk_a,
      rst        => rst,
      sysref     => sysref_a,
      trig_async => trig_a,
      start      => start_a,
      waited     => waited_a
    );

  board_b : entity work.sysref_trigger
    port map (
      clk        => clk_b,
      rst        => rst,
      sysref     => sysref_b,
      trig_async => trig_b,
      start      => start_b,
      waited     => waited_b
    );

end architecture sim;
