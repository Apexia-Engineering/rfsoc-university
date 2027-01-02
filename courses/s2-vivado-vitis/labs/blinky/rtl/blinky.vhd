-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Four LEDs that tell you what works. RFSoC University, S2 module 11.
--   led(0)  on for half a second, off for half a second: the clock runs, at the right rate
--   led(1)  the opposite of led(0)
--   led(2)  on while the reset button is held: an input works
--   led(3)  always on: the bitstream is loaded and the pins are right

library ieee;
  use ieee.std_logic_1164.all;

entity blinky is
  generic (
    CLK_HZ : positive := 100_000_000
  );
  port (
    clk   : in    std_logic;
    rst_n : in    std_logic;                    -- a button, low while pressed
    led   : out   std_logic_vector(3 downto 0)
  );
end entity blinky;

architecture rtl of blinky is

  constant HALF : positive := CLK_HZ / 2;       -- clock cycles in half a second

  -- The button has no clock of its own, so it passes through two flip-flops first.
  signal rst_sync : std_logic_vector(1 downto 0) := "11";
  signal count    : natural range 0 to HALF - 1  := 0;
  signal phase    : std_logic                    := '0';

  attribute async_reg             : string;
  attribute async_reg of rst_sync : signal is "TRUE";

begin

  blink : process (clk)
  begin

    if rising_edge(clk) then
      rst_sync <= rst_sync(0) & rst_n;
      if rst_sync(1) = '0' then
        count <= 0;
        phase <= '0';
      elsif count = HALF - 1 then
        count <= 0;
        phase <= not phase;
      else
        count <= count + 1;
      end if;
    end if;

  end process blink;

  led(0) <= phase;
  led(1) <= not phase;
  led(2) <= not rst_sync(1);
  led(3) <= '1';

end architecture rtl;
