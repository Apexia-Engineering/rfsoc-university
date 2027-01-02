-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- delay2: q is d, two clocks later.
-- RFSoC University, F6 module 3. Reference answer: one clock name for both registers.

library ieee;
use ieee.std_logic_1164.all;

entity delay2 is
  port (
    clk : in    std_logic;
    d   : in    std_logic_vector(7 downto 0);
    q   : out   std_logic_vector(7 downto 0)
  );
end entity delay2;

architecture rtl of delay2 is

  signal mid : std_logic_vector(7 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      mid <= d;
    end if;

  end process;

  process (clk)
  begin

    if rising_edge(clk) then
      q <= mid;
    end if;

  end process;

end architecture rtl;
