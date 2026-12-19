-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- compare8: compares two 8-bit unsigned numbers.
-- RFSoC University, F2 module 3.
--
-- This file is complete except for one line: GHDL cannot find the type
-- unsigned. Add the use clause that declares it. Do not change anything else.

library ieee;
use ieee.std_logic_1164.all;

entity compare8 is
  port (
    a  : in    unsigned(7 downto 0);
    b  : in    unsigned(7 downto 0);
    gt : out   std_logic; -- a > b
    eq : out   std_logic  -- a = b
  );
end entity compare8;

architecture rtl of compare8 is

begin

  gt <= '1' when a > b else
        '0';
  eq <= '1' when a = b else
        '0';

end architecture rtl;
