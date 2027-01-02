-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- One NCO whose settings change only on an event, the way the RF data converter's do.
--
--   freq, phase   the new settings. They are copied into holding registers when arm is 1.
--   arm           1 for one cycle: apply the held settings on the next event
--   arm_rst       with arm: also set the phase accumulator to zero on that event
--   event_i       the shared update event, 1 for one cycle
--   armed         1 from the cycle after arm until the event that uses it
--   angle         accumulator (top PH_W bits) plus phase offset; full scale is 360 degrees
--
-- One shot: an event uses the settings and disarms. An arm in the same cycle as an event is too
-- late for that event and waits for the next one.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity nco_ch is
  generic (
    ACC_W : positive := 48;
    PH_W  : positive := 18
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    freq    : in    signed(ACC_W - 1 downto 0);
    phase   : in    signed(PH_W - 1 downto 0);
    arm     : in    std_logic;
    arm_rst : in    std_logic;
    event_i : in    std_logic;
    armed   : out   std_logic;
    angle   : out   signed(PH_W - 1 downto 0)
  );
end entity nco_ch;

architecture rtl of nco_ch is

  signal acc      : signed(ACC_W - 1 downto 0) := (others => '0');
  signal freq_act : signed(ACC_W - 1 downto 0) := (others => '0');
  signal ph_act   : signed(PH_W - 1 downto 0)  := (others => '0');

begin

  armed <= '0';

  main : process (clk)
  begin

    if rising_edge(clk) then
      acc <= acc + freq_act;

      -- Your turn. This version applies the settings at once, so channels that are armed one
      -- after another never start together. Hold them, and use them on the next event.
      if arm = '1' then
        freq_act <= freq;
        ph_act   <= phase;
        if arm_rst = '1' then
          acc <= (others => '0');
        end if;
      end if;

      angle <= acc(ACC_W - 1 downto ACC_W - PH_W) + ph_act;

      if rst = '1' then
        acc      <= (others => '0');
        freq_act <= (others => '0');
        ph_act   <= (others => '0');
        angle    <= (others => '0');
      end if;
    end if;

  end process main;

end architecture rtl;
