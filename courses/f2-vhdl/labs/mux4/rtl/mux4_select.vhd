-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mux4_select: a 4-to-1 multiplexer as a selected signal assignment.
-- RFSoC University, F2 module 4. Given: the other two must behave the same.

library ieee;
use ieee.std_logic_1164.all;

entity mux4_select is
  port (
    d   : in    std_logic_vector(3 downto 0);
    sel : in    std_logic_vector(1 downto 0);
    y   : out   std_logic
  );
end entity mux4_select;

architecture rtl of mux4_select is

begin

  with sel select y <=
    d(0) when "00",
    d(1) when "01",
    d(2) when "10",
    d(3) when "11",
    'X' when others;

end architecture rtl;
