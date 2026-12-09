-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- messy: the S1 counter, written badly on purpose. It compiles and works.
-- S1 module 5 has you fix its style with VSG. Do not copy this layout.
LIBRARY IEEE;
USE IEEE.STD_LOGIC_1164.ALL;
use ieee.numeric_std.all;
ENTITY messy IS
generic(width:positive:=4);
  PORT(clk,rst,en:IN std_logic;
  count : OUT std_logic_vector(width-1 DOWNTO 0));
END messy;
ARCHITECTURE RTL OF messy IS
signal q:unsigned(width-1 downto 0):=(others=>'0');
BEGIN
PROCESS(clk) BEGIN
IF rising_edge(clk) THEN
      IF rst='1' THEN q<=(others=>'0');
   ELSIF en='1' THEN q<=q+1; END IF;
END IF;
end process;
count<=std_logic_vector(q);
END ARCHITECTURE;
