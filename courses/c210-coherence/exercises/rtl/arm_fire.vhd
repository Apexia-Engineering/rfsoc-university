-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The arming logic of one channel, on its own: an event applies the new setting only if the
-- channel was armed before it. uses counts the settings applied so far.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity arm_fire is
  port (
    clk    : in    std_logic;
    rst    : in    std_logic;
    arm    : in    std_logic;
    sysref : in    std_logic;
    armed  : out   std_logic;
    uses   : out   std_logic_vector(3 downto 0)
  );
end entity arm_fire;

architecture rtl of arm_fire is

  signal pending : std_logic            := '0';
  signal count   : unsigned(3 downto 0) := (others => '0');

begin

  armed <= pending;
  uses  <= std_logic_vector(count);

  main : process (clk)
  begin

    if rising_edge(clk) then
      if sysref = '1' and pending = '1' then
        pending <= '0';
        count   <= count + 1;
      end if;
      if arm = '1' then
        pending <= '1';
      end if;
      if rst = '1' then
        pending <= '0';
        count   <= (others => '0');
      end if;
    end if;

  end process main;

end architecture rtl;
