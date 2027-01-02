-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Freezes the background calibration of a group of RF-ADCs, all together.
--
--   sig_det(i)  1 while channel i has enough signal to learn from (asynchronous: the RF-ADC's
--               own magnitude detector, or your level meter)
--   force_frz   1 freezes the group whatever the signal does (synchronous to clk)
--   freeze      to int_cal_freeze of every channel; all bits always agree
--
-- Rules, from PG269: freeze when a channel has been quiet for longer than HOLD cycles, and never
-- change the freeze signal twice within DWELL cycles. At 100 MHz, 100 us is HOLD = 10000 and
-- 7 us is DWELL = 700. Out of reset the group is frozen: learning starts once every channel
-- has signal.

library ieee;
use ieee.std_logic_1164.all;

entity freeze_ctrl is
  generic (
    N_CH  : positive := 8;
    HOLD  : positive := 10000;
    DWELL : positive := 700
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    sig_det   : in    std_logic_vector(N_CH - 1 downto 0);
    force_frz : in    std_logic;
    freeze    : out   std_logic_vector(N_CH - 1 downto 0)
  );
end entity freeze_ctrl;

architecture rtl of freeze_ctrl is

  signal meta  : std_logic_vector(N_CH - 1 downto 0) := (others => '0');
  signal level : std_logic_vector(N_CH - 1 downto 0) := (others => '0');
  signal ready : std_logic;
  signal quiet : natural range 0 to HOLD             := HOLD;
  signal hush  : natural range 0 to DWELL - 1        := 0;
  signal want  : std_logic;
  signal frz   : std_logic                           := '1';

begin

  ready  <= and level;
  want   <= '1' when force_frz = '1' or quiet = HOLD else
            '0';
  freeze <= (others => frz);

  main : process (clk)
  begin

    if rising_edge(clk) then
      meta  <= sig_det;
      level <= meta;

      -- How long has at least one channel been quiet? Stop counting at HOLD.
      if ready = '1' then
        quiet <= 0;
      elsif quiet /= HOLD then
        quiet <= quiet + 1;
      end if;

      -- One change, then DWELL cycles of silence.
      if hush /= 0 then
        hush <= hush - 1;
      elsif want /= frz then
        frz  <= want;
        hush <= DWELL - 1;
      end if;

      if rst = '1' then
        meta  <= (others => '0');
        level <= (others => '0');
        quiet <= HOLD;
        hush  <= 0;
        frz   <= '1';
      end if;
    end if;

  end process main;

end architecture rtl;
