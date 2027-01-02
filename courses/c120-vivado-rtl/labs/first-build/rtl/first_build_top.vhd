-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The top level: the block design with the processor, and our logic beside it.

library ieee;
  use ieee.std_logic_1164.all;

entity first_build_top is
  port (
    led : out   std_logic_vector(3 downto 0) -- the four white LEDs, high is on
  );
end entity first_build_top;

architecture rtl of first_build_top is

  signal clk    : std_logic;
  signal resetn : std_logic;

begin

  -- Vivado writes system_wrapper from the block design.
  processor : entity work.system_wrapper
    port map (
      clk    => clk,
      resetn => resetn
    );

  core : entity work.first_build
    port map (
      clk    => clk,
      resetn => resetn,
      led    => led
    );

end architecture rtl;
