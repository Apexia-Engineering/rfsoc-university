-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- energy: adds up the squares of 16-bit samples in an integer. F2 module 8, gut check.
-- The sum has no room for more than two loud samples.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity energy is
  port (
    clk   : in    std_logic;
    clr   : in    std_logic;
    x     : in    signed(15 downto 0);
    total : out   integer
  );
end entity energy;

architecture rtl of energy is

  signal sum : integer := 0;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if clr = '1' then
        sum <= 0;
      else
        sum <= sum + to_integer(x) * to_integer(x);
      end if;
    end if;

  end process;

  total <= sum;

end architecture rtl;
