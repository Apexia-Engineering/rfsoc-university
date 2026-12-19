-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- seg7: hexadecimal digit to seven-segment pattern, one case statement.
-- RFSoC University, F2 module 5. Given.
--
-- seg(0) drives segment a and seg(6) drives segment g; '1' lights a segment.
--
--      a
--    f   b
--      g
--    e   c
--      d

library ieee;
use ieee.std_logic_1164.all;

entity seg7 is
  port (
    digit : in    std_logic_vector(3 downto 0);
    seg   : out   std_logic_vector(6 downto 0) -- "gfedcba"
  );
end entity seg7;

architecture rtl of seg7 is

begin

  process (all)
  begin

    case digit is

      when x"0" =>

        seg <= "0111111";

      when x"1" =>

        seg <= "0000110";

      when x"2" =>

        seg <= "1011011";

      when x"3" =>

        seg <= "1001111";

      when x"4" =>

        seg <= "1100110";

      when x"5" =>

        seg <= "1101101";

      when x"6" =>

        seg <= "1111101";

      when x"7" =>

        seg <= "0000111";

      when x"8" =>

        seg <= "1111111";

      when x"9" =>

        seg <= "1101111";

      when x"A" =>

        seg <= "1110111";

      when x"B" =>

        seg <= "1111100";

      when x"C" =>

        seg <= "0111001";

      when x"D" =>

        seg <= "1011110";

      when x"E" =>

        seg <= "1111001";

      when x"F" =>

        seg <= "1110001";

      when others =>

        seg <= (others => 'X'); -- 'U', 'X' or 'Z' on digit: simulation only

    end case;

  end process;

end architecture rtl;
