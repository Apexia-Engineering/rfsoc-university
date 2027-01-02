-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The smallest design that proves a whole project: the processor's clock and reset reach the logic.
--   led(0)  on and off 0.75 times a second: pl_clk0 runs, at about 100 MHz
--   led(1)  twice as fast as led(0)
--   led(2)  on once the reset is released
--   led(3)  always on: the bitstream is loaded and the pins are right
-- It has 27 registers, one for each bit of the counter. Remember that number.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity first_build is
  generic (
    BITS : positive := 27
  );
  port (
    clk    : in    std_logic; -- pl_clk0
    resetn : in    std_logic; -- low means reset
    led    : out   std_logic_vector(3 downto 0)
  );
end entity first_build;

architecture rtl of first_build is

  signal count : unsigned(BITS - 1 downto 0) := (others => '0');

begin

  counter : process (clk)
  begin

    if rising_edge(clk) then
      if resetn = '0' then
        count <= (others => '0');
      else
        count <= count + 1;
      end if;
    end if;

  end process counter;

  led(0) <= count(BITS - 1);
  led(1) <= count(BITS - 2);
  led(2) <= resetn;
  led(3) <= '1';

end architecture rtl;
