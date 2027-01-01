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
        if seen = '1' then
          -- count is 0 in the first clock after an edge, so the period is one more than it reads.
          per_r <= count + 1;
          if count + 1 = EXPECT then
            if streak /= GOOD then
              streak <= streak + 1;
            end if;
          else
            streak <= 0;
            err_r  <= err_r + 1;
          end if;
        end if;
      elsif expired = '1' then
        -- SYSREF has stopped. Forget the last edge, so its return is not counted as a bad period.
        streak <= 0;
        seen   <= '0';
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
