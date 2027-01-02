-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The board top level: the block design (processor and AXI GPIO) and the LED controller.

library ieee;
  use ieee.std_logic_1164.all;

entity gpio_blinky_top is
  port (
    sw  : in    std_logic_vector(3 downto 0); -- slide switches, high when on
    pb  : in    std_logic_vector(3 downto 0); -- push buttons, high while pressed
    led : out   std_logic_vector(3 downto 0)  -- white LEDs, high is on
  );
end entity gpio_blinky_top;

architecture rtl of gpio_blinky_top is

  signal clk    : std_logic;
  signal resetn : std_logic;
  signal ctrl   : std_logic_vector(31 downto 0);
  signal status : std_logic_vector(31 downto 0);

begin

  -- Vivado writes system_wrapper from the block design.
  processor : entity work.system_wrapper
    port map (
      clk    => clk,
      resetn => resetn,
      ctrl   => ctrl,
      status => status
    );

  core : entity work.led_ctrl
    port map (
      clk    => clk,
      resetn => resetn,
      ctrl   => ctrl,
      status => status,
      sw     => sw,
      pb     => pb,
      led    => led
    );

end architecture rtl;
