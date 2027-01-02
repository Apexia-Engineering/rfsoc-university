-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- N_CH NCOs behind one host port and one gated event.
--
-- The host reaches one channel at a time (ch), as a processor writing registers does. gate = 1
-- holds back the events, like switching off the SYSREF receiver while the channels are armed.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity nco_bank is
  generic (
    N_CH  : positive := 4;
    ACC_W : positive := 48;
    PH_W  : positive := 18
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    ch      : in    unsigned(3 downto 0);
    freq    : in    signed(ACC_W - 1 downto 0);
    phase   : in    signed(PH_W - 1 downto 0);
    arm     : in    std_logic;
    arm_rst : in    std_logic;
    sysref  : in    std_logic;
    gate    : in    std_logic;
    armed   : out   std_logic_vector(N_CH - 1 downto 0);
    angles  : out   std_logic_vector(N_CH * PH_W - 1 downto 0)
  );
end entity nco_bank;

architecture rtl of nco_bank is

  signal update : std_logic;

begin

  update <= sysref and not gate;

  g_ch : for i in 0 to N_CH - 1 generate

    signal mine : std_logic;

  begin

    mine <= arm when ch = i else
            '0';

    u_nco : entity work.nco_ch
      generic map (
        ACC_W => ACC_W,
        PH_W  => PH_W
      )
      port map (
        clk                     => clk,
        rst                     => rst,
        freq                    => freq,
        phase                   => phase,
        arm                     => mine,
        arm_rst                 => arm_rst,
        event_i                 => update,
        armed                   => armed(i),
        std_logic_vector(angle) => angles((i + 1) * PH_W - 1 downto i * PH_W)
      );

  end generate g_ch;

end architecture rtl;
