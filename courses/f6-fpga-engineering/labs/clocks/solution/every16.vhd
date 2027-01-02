-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- every16: keep one sample out of every 16. RFSoC University, F6 module 5.
-- Reference answer: one clock for everything, and an enable once every 16 clocks.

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

  signal count : unsigned(3 downto 0) := (others => '0');
  signal tick  : std_logic            := '0';

begin

  process (clk)
  begin

    if rising_edge(clk) then
      count <= count + 1;
      tick  <= '1' when count = 14 else '0';
      if tick = '1' then
        q <= d;
      end if;
    end if;

  end process;

end architecture rtl;
