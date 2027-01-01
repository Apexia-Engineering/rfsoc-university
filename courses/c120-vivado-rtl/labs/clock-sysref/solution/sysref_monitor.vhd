-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sysref_monitor: capture SYSREF in the PL, hand it on, and measure whether it arrives steadily.
-- RFSoC University, 120 module 10.
--
--   sysref_q   SYSREF after two registers, for the converter IP's user_sysref_adc / _dac
--   period     clocks between the last two rising edges
--   steady     the last 16 periods were all the same. Goes low at the first one that differs
--
-- With a legal SYSREF that meets setup and hold, period never changes. If it moves by one
-- clock, the edge is being sampled while it changes, and synchronization built on it is a lottery.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity sysref_monitor is
  port (
    aclk     : in    std_logic;
    aresetn  : in    std_logic;
    sysref   : in    std_logic; -- from the input buffer, synchronous to aclk by design
    sysref_q : out   std_logic;
    period   : out   std_logic_vector(15 downto 0);
    steady   : out   std_logic
  );
end entity sysref_monitor;

architecture rtl of sysref_monitor is

  signal s1    : std_logic;
  signal s2    : std_logic;
  signal s3    : std_logic;
  signal rise  : std_logic;
  signal count : unsigned(15 downto 0);
  signal same  : natural range 0 to 16;                     -- equal periods in a row, up to 16
  signal first : std_logic;                                 -- the first edge after reset ends no period

begin

  process (aclk)
  begin

    if rising_edge(aclk) then
      s1 <= sysref;
      s2 <= s1;
      s3 <= s2;
    end if;

  end process;

  sysref_q <= s2;
  rise     <= s2 and not s3;

  process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        count  <= (others => '0');
        period <= (others => '0');
        same   <= 0;
        steady <= '0';
        first  <= '1';
      elsif rise = '1' then
        count <= to_unsigned(1, 16);                        -- this clock is the first of the next period
        first <= '0';
        if first = '0' then
          period <= std_logic_vector(count);
          if count /= unsigned(period) then
            same   <= 1;
            steady <= '0';
          elsif same >= 15 then
            same   <= 16;
            steady <= '1';
          else
            same <= same + 1;
          end if;
        end if;
      elsif count /= x"FFFF" then
        count <= count + 1;
      end if;
    end if;

  end process;

end architecture rtl;
