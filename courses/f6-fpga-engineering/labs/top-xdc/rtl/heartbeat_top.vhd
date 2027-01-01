-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- heartbeat_top: a complete top level for the RFSoC 4x2. One clock comes in, one
-- LED beats, and three LEDs count button presses. RFSoC University, F6 module 2.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

library unisim;
use unisim.vcomponents.all;

entity heartbeat_top is
  port (
    clk200_p : in    std_logic; -- 200 MHz differential clock from the board
    clk200_n : in    std_logic;
    pb       : in    std_logic; -- push button, no clock of its own
    led      : out   std_logic_vector(3 downto 0)
  );
end entity heartbeat_top;

architecture rtl of heartbeat_top is

  signal clk_pad : std_logic;
  signal clk     : std_logic;
  signal ticks   : unsigned(26 downto 0)        := (others => '0');
  signal pb_sync : std_logic_vector(2 downto 0) := (others => '0');
  signal presses : unsigned(2 downto 0)         := (others => '0');

  attribute async_reg            : string;
  attribute async_reg of pb_sync : signal is "true";

begin

  -- The two halves of the clock pair become one signal, then go onto the clock network.
  ibufds_inst : component ibufds
    port map (
      i  => clk200_p,
      ib => clk200_n,
      o  => clk_pad
    );

  bufg_inst : component bufg
    port map (
      i => clk_pad,
      o => clk
    );

  process (clk)
  begin

    if rising_edge(clk) then
      ticks   <= ticks + 1;
      pb_sync <= pb_sync(1 downto 0) & pb;
      if pb_sync(1) = '1' and pb_sync(2) = '0' then
        presses <= presses + 1;
      end if;
    end if;

  end process;

  led <= std_logic_vector(presses) & ticks(26);

end architecture rtl;
