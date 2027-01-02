-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The blinky on the RFSoC 4x2's pins. The clock arrives on two wires, so it needs a
-- differential input buffer (IBUFDS) before the global clock buffer (BUFG).

library ieee;
  use ieee.std_logic_1164.all;

library unisim;
  use unisim.vcomponents.all;

entity blinky_4x2 is
  port (
    sys_clk_p : in    std_logic;                   -- 100 MHz from the Si5395, always running
    sys_clk_n : in    std_logic;
    urst_n    : in    std_logic;                   -- the URST button, low while pressed
    led       : out   std_logic_vector(3 downto 0) -- the four white LEDs, high is on
  );
end entity blinky_4x2;

architecture rtl of blinky_4x2 is

  signal clk_in : std_logic;
  signal clk    : std_logic;

begin

  clk_ibuf : component ibufds
    port map (
      i  => sys_clk_p,
      ib => sys_clk_n,
      o  => clk_in
    );

  clk_bufg : component bufg
    port map (
      i => clk_in,
      o => clk
    );

  core : entity work.blinky
    generic map (
      CLK_HZ => 100_000_000
    )
    port map (
      clk   => clk,
      rst_n => urst_n,
      led   => led
    );

end architecture rtl;
