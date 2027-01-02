-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- 220 module 3: give every clock cycle a time of day. `sec` counts PPS edges and `tick` counts
-- clocks since the last one. Software loads `sec` for the next edge, never for the one just gone.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity pps_timestamp is
  generic (
    TICKS : positive := 307_200_000 -- clocks in one second, nominal
  );
  port (
    clk        : in    std_logic;
    rst        : in    std_logic;
    pps_async  : in    std_logic;                     -- one pulse per second, unrelated to clk
    set_valid  : in    std_logic;                     -- high for one clock: at the next PPS, sec becomes set_sec
    set_sec    : in    std_logic_vector(31 downto 0);
    start_arm  : in    std_logic;                     -- high for one clock: raise start at start_sec and start_tick
    start_sec  : in    std_logic_vector(31 downto 0);
    start_tick : in    std_logic_vector(31 downto 0);
    sec        : out   std_logic_vector(31 downto 0);
    tick       : out   std_logic_vector(31 downto 0);
    last_count : out   std_logic_vector(31 downto 0); -- clocks between the last two PPS edges
    pps_lost   : out   std_logic;                     -- no PPS for one and a half seconds
    start      : out   std_logic                      -- high for one clock
  );
end entity pps_timestamp;

architecture rtl of pps_timestamp is

  signal pps_sync    : std_logic_vector(2 downto 0);
  signal sec_r       : unsigned(31 downto 0) := (others => '0');
  signal tick_r      : unsigned(31 downto 0) := (others => '0');
  signal next_sec    : unsigned(31 downto 0) := (others => '0');
  signal set_pending : std_logic;
  signal armed       : std_logic;
  signal at_sec      : unsigned(31 downto 0) := (others => '0');
  signal at_tick     : unsigned(31 downto 0) := (others => '0');

begin

  sec  <= std_logic_vector(sec_r);
  tick <= std_logic_vector(tick_r);

  process (clk)
  begin

    if rising_edge(clk) then
      pps_sync <= pps_sync(1 downto 0) & pps_async;

      if pps_sync(1) = '1' and pps_sync(2) = '0' then
        tick_r      <= (others => '0');
        last_count  <= std_logic_vector(tick_r + 1);
        sec_r       <= sec_r + 1;
        set_pending <= '0';
        pps_lost    <= '0';
        if set_pending = '1' then
          sec_r <= next_sec;
        end if;
      else
        tick_r <= tick_r + 1;
        if tick_r = TICKS + TICKS / 2 then
          pps_lost <= '1';
        end if;
      end if;
      if set_valid = '1' then
        next_sec    <= unsigned(set_sec);
        set_pending <= '1';
      end if;

      start <= '0';
      if armed = '1' and sec_r = at_sec and tick_r = at_tick then
        start <= '1';
        armed <= '0';
      end if;
      if start_arm = '1' then
        armed   <= '1';
        at_sec  <= unsigned(start_sec);
        at_tick <= unsigned(start_tick);
      end if;

      if rst = '1' then
        pps_sync    <= (others => '0');
        tick_r      <= (others => '0');
        last_count  <= (others => '0');
        sec_r       <= (others => '0');
        set_pending <= '0';
        next_sec    <= (others => '0');
        pps_lost    <= '0';
        armed       <= '0';
        at_sec      <= (others => '0');
        at_tick     <= (others => '0');
        start       <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
