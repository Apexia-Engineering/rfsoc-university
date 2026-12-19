-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- comparator: orders two WIDTH-bit unsigned numbers.
-- RFSoC University, F2 module 14. Given.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity comparator is
  generic (
    WIDTH : positive := 8
  );
  port (
    a  : in    std_logic_vector(WIDTH - 1 downto 0);
    b  : in    std_logic_vector(WIDTH - 1 downto 0);
    lt : out   std_logic;
    eq : out   std_logic;
    gt : out   std_logic
  );
end entity comparator;

architecture rtl of comparator is

begin

  -- Compare as numbers. Comparing the raw vectors would use dictionary order
  -- (module 6), which only agrees with numeric order when the widths match.
  lt <= '1' when unsigned(a) < unsigned(b) else
        '0';
  eq <= '1' when unsigned(a) = unsigned(b) else
        '0';
  gt <= '1' when unsigned(a) > unsigned(b) else
        '0';

end architecture rtl;
