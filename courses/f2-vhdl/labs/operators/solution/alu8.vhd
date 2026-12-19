-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- alu8: eight operations on two 8-bit operands.
-- RFSoC University, F2 module 6 (reference answer).
--
--   op   y
--   000  a + b           (wraps at 8 bits)
--   001  a - b           (wraps at 8 bits)
--   010  a and b
--   011  a or b
--   100  a xor b
--   101  a shifted left one place, 0 in
--   110  a shifted right one place, sign bit copied (a is signed)
--   111  x"01" when a < b as signed numbers, else x"00"

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity alu8 is
  port (
    a  : in    std_logic_vector(7 downto 0);
    b  : in    std_logic_vector(7 downto 0);
    op : in    std_logic_vector(2 downto 0);
    y  : out   std_logic_vector(7 downto 0)
  );
end entity alu8;

architecture rtl of alu8 is

begin

  process (all)
  begin

    case op is

      when "000" =>

        y <= std_logic_vector(unsigned(a) + unsigned(b));

      when "001" =>

        y <= std_logic_vector(unsigned(a) - unsigned(b));

      when "010" =>

        y <= a and b;

      when "011" =>

        y <= a or b;

      when "100" =>

        y <= a xor b;

      when "101" =>

        y <= std_logic_vector(shift_left(unsigned(a), 1));

      when "110" =>

        y <= std_logic_vector(shift_right(signed(a), 1));

      when "111" =>

        if signed(a) < signed(b) then
          y <= x"01";
        else
          y <= x"00";
        end if;

      when others =>

        y <= (others => 'X');

    end case;

  end process;

end architecture rtl;
