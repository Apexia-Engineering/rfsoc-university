-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- every16: keep one sample out of every 16. RFSoC University, F6 module 5.
-- STARTER: it works in simulation, and it makes a second clock out of logic.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity every16 is
  port (
    clk : in    std_logic;
    d   : in    std_logic_vector(7 downto 0);
    q   : out   std_logic_vector(7 downto 0)
  );
end entity every16;

architecture rtl of every16 is

  signal count    : unsigned(3 downto 0) := (others => '0');
  signal slow_clk : std_logic            := '0';

begin

  divide : process (clk)
  begin

    if rising_edge(clk) then
      count    <= count + 1;
      slow_clk <= count(3);
    end if;

  end process divide;

  keep : process (slow_clk)
  begin

    if rising_edge(slow_clk) then
      q <= d;
    end if;

  end process keep;

end architecture rtl;
