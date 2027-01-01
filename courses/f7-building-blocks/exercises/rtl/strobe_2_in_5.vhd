-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- strobe_2_in_5: a clock enable for two of every five clocks, with its phase visible.
-- RFSoC University, F7 module 6. tools/check_waves.py simulates this file to prove the answer to
-- the strobe timing puzzle.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity strobe_2_in_5 is
  port (
    clk    : in    std_logic;
    rst    : in    std_logic; -- synchronous
    phase  : out   std_logic_vector(2 downto 0);
    strobe : out   std_logic
  );
end entity strobe_2_in_5;

architecture rtl of strobe_2_in_5 is

  signal count : natural range 0 to 4;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      strobe <= '0';
      if rst = '1' then
        count <= 0;
      elsif count + 2 >= 5 then
        count  <= count + 2 - 5;
        strobe <= '1';
      else
        count <= count + 2;
      end if;
    end if;

  end process;

  phase <= std_logic_vector(to_unsigned(count, 3));

end architecture rtl;
