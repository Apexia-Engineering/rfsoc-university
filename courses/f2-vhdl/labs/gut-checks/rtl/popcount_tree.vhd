-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- popcount_tree: the same count as popcount16, added in pairs. F2 module 12.
-- make counts compares its size with the loop's. Both give the same answer for every word.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity popcount_tree is
  port (
    bits  : in    std_logic_vector(15 downto 0);
    count : out   unsigned(4 downto 0) -- 0 to 16
  );
end entity popcount_tree;

architecture rtl of popcount_tree is

  type level_t is array(natural range <>) of unsigned(4 downto 0);

  signal pairs  : level_t(0 to 7);
  signal fours  : level_t(0 to 3);
  signal eights : level_t(0 to 1);

begin

  add_pairs : for i in pairs'range generate
    pairs(i) <= ("0000" & bits(2 * i)) + ("0000" & bits(2 * i + 1));
  end generate add_pairs;

  add_fours : for i in fours'range generate
    fours(i) <= pairs(2 * i) + pairs(2 * i + 1);
  end generate add_fours;

  add_eights : for i in eights'range generate
    eights(i) <= fours(2 * i) + fours(2 * i + 1);
  end generate add_eights;

  count <= eights(0) + eights(1);

end architecture rtl;
