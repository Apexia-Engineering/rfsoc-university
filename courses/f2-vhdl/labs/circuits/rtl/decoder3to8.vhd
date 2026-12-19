-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- decoder3to8: one output line per input code, all low when disabled.
-- RFSoC University, F2 module 14. Given.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity decoder3to8 is
  port (
    en  : in    std_logic;
    sel : in    std_logic_vector(2 downto 0);
    y   : out   std_logic_vector(7 downto 0) -- y(sel) = '1' when en = '1'
  );
end entity decoder3to8;

architecture rtl of decoder3to8 is

begin

  process (all)
  begin

    y <= (others => '0');

    if en = '1' then
      y(to_integer(unsigned(sel))) <= '1';
    end if;

  end process;

end architecture rtl;
