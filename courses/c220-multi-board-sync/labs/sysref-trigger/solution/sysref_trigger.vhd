-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- 220 module 2: start on the first SYSREF edge after a trigger, so that every board starts on the
-- same one. `waited` says how many clocks passed between the two.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sysref_trigger is
  port (
    clk        : in    std_logic;
    rst        : in    std_logic;
    sysref     : in    std_logic;                   -- already captured in this clock domain
    trig_async : in    std_logic;                   -- from a cable, unrelated to clk
    start      : out   std_logic;                   -- high for one clock
    waited     : out   std_logic_vector(7 downto 0) -- clocks from the trigger to the SYSREF edge, stops at 255
  );
end entity sysref_trigger;

architecture rtl of sysref_trigger is

  signal trig_sync : std_logic_vector(2 downto 0);
  signal sysref_d  : std_logic;
  signal pending   : std_logic;
  signal count     : unsigned(7 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      trig_sync <= trig_sync(1 downto 0) & trig_async;
      sysref_d  <= sysref;
      start     <= '0';
      if pending = '1' then
        if sysref = '1' and sysref_d = '0' then
          start   <= '1';
          waited  <= std_logic_vector(count);
          pending <= '0';
        elsif count /= 255 then
          count <= count + 1;
        end if;
      elsif trig_sync(1) = '1' and trig_sync(2) = '0' then
        pending <= '1';
        count   <= to_unsigned(1, count'length);
      end if;
      if rst = '1' then
        trig_sync <= (others => '0');
        sysref_d  <= '0';
        pending   <= '0';
        start     <= '0';
        waited    <= (others => '0');
        count     <= (others => '0');
      end if;
    end if;

  end process;

end architecture rtl;
