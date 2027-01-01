-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- Two boards, each with its own clock, PPS cable and software. A simulated second is only 3072
-- clocks long, so that a test can run through many of them.

library ieee;
use ieee.std_logic_1164.all;

entity two_boards is
  port (
    clk_a        : in    std_logic;
    clk_b        : in    std_logic;
    rst          : in    std_logic;
    pps_a        : in    std_logic;
    pps_b        : in    std_logic;
    set_valid_a  : in    std_logic;
    set_valid_b  : in    std_logic;
    set_sec_a    : in    std_logic_vector(31 downto 0);
    set_sec_b    : in    std_logic_vector(31 downto 0);
    start_arm_a  : in    std_logic;
    start_arm_b  : in    std_logic;
    start_sec_a  : in    std_logic_vector(31 downto 0);
    start_sec_b  : in    std_logic_vector(31 downto 0);
    start_tick_a : in    std_logic_vector(31 downto 0);
    start_tick_b : in    std_logic_vector(31 downto 0);
    sec_a        : out   std_logic_vector(31 downto 0);
    sec_b        : out   std_logic_vector(31 downto 0);
    tick_a       : out   std_logic_vector(31 downto 0);
    tick_b       : out   std_logic_vector(31 downto 0);
    last_count_a : out   std_logic_vector(31 downto 0);
    last_count_b : out   std_logic_vector(31 downto 0);
    pps_lost_a   : out   std_logic;
    pps_lost_b   : out   std_logic;
    start_a      : out   std_logic;
    start_b      : out   std_logic
  );
end entity two_boards;

architecture sim of two_boards is

begin

  board_a : entity work.pps_timestamp
    generic map (
      TICKS => 3072
    )
    port map (
      clk        => clk_a,
      rst        => rst,
      pps_async  => pps_a,
      set_valid  => set_valid_a,
      set_sec    => set_sec_a,
      start_arm  => start_arm_a,
      start_sec  => start_sec_a,
      start_tick => start_tick_a,
      sec        => sec_a,
      tick       => tick_a,
      last_count => last_count_a,
      pps_lost   => pps_lost_a,
      start      => start_a
    );

  board_b : entity work.pps_timestamp
    generic map (
      TICKS => 3072
    )
    port map (
      clk        => clk_b,
      rst        => rst,
      pps_async  => pps_b,
      set_valid  => set_valid_b,
      set_sec    => set_sec_b,
      start_arm  => start_arm_b,
      start_sec  => start_sec_b,
      start_tick => start_tick_b,
      sec        => sec_b,
      tick       => tick_b,
      last_count => last_count_b,
      pps_lost   => pps_lost_b,
      start      => start_b
    );

end architecture sim;
