-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- blinker: toggles led every HALF_PERIOD clock cycles.
-- RFSoC University, F2 module 1. On a board with a 100 MHz clock,
-- HALF_PERIOD = 50_000_000 blinks the LED once a second.

library ieee;
use ieee.std_logic_1164.all;

entity blinker is
  generic (
    HALF_PERIOD : positive := 50_000_000 -- clock cycles per half blink
  );
  port (
    clk : in    std_logic;
    rst : in    std_logic; -- synchronous, active high
    led : out   std_logic
  );
end entity blinker;

architecture rtl of blinker is

  signal count : natural range 0 to HALF_PERIOD - 1;
  signal state : std_logic;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count <= 0;
        state <= '0';
      elsif count = HALF_PERIOD - 1 then
        count <= 0;
        state <= not state;
      else
        count <= count + 1;
      end if;
    end if;

  end process;

  led <= state;

end architecture rtl;
