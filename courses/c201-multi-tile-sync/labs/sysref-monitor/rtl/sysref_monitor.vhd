-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Watch a captured SYSREF: measure its period in clocks and say when it is wrong.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity sysref_monitor is
  generic (
    EXPECT : positive := 100;
    GOOD   : positive := 4
  );
  port (
    clk         : in    std_logic;
    rst         : in    std_logic;
    sysref_rise : in    std_logic;
    period      : out   std_logic_vector(15 downto 0);
    locked      : out   std_logic;
    errors      : out   std_logic_vector(15 downto 0)
  );
end entity sysref_monitor;

architecture rtl of sysref_monitor is

  constant TIMEOUT : positive := 2 * EXPECT;

  signal count   : unsigned(15 downto 0)   := (others => '0');
  signal seen    : std_logic               := '0';
  signal streak  : natural range 0 to GOOD := 0;
  signal per_r   : unsigned(15 downto 0)   := (others => '0');
  signal err_r   : unsigned(15 downto 0)   := (others => '0');
  signal expired : std_logic;

begin

  expired <= '1' when count = TIMEOUT - 1 else
             '0';

  main : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count  <= (others => '0');
        seen   <= '0';
        streak <= 0;
        per_r  <= (others => '0');
        err_r  <= (others => '0');
      elsif sysref_rise = '1' then
        count <= (others => '0');
        seen  <= '1';
      -- YOUR CODE 1. If this is not the first edge:
      --   store the period in per_r (how many clocks since the last edge? count is 0 in the clock
      --   after an edge);
      --   if it equals EXPECT, add 1 to streak, but never past GOOD;
      --   if not, clear streak and add 1 to err_r.

      -- YOUR CODE 2. If SYSREF stops, `expired` goes high. Then clear streak and seen.
      else
        count <= count + 1;
      end if;
    end if;

  end process main;

  period <= std_logic_vector(per_r);
  errors <= std_logic_vector(err_r);
  locked <= '1' when streak = GOOD else
            '0';

end architecture rtl;
