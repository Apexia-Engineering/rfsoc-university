-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mux4_when: a 4-to-1 multiplexer as a conditional signal assignment.
-- RFSoC University, F2 module 4.
--
-- Your turn: replace the line below with one conditional signal assignment
-- (when ... else) that selects d(0) to d(3) the way mux4_select does.

library ieee;
use ieee.std_logic_1164.all;

entity mux4_when is
  port (
    d   : in    std_logic_vector(3 downto 0);
    sel : in    std_logic_vector(1 downto 0);
    y   : out   std_logic
  );
end entity mux4_when;

architecture rtl of mux4_when is

begin

  y <= '0'; -- TODO

end architecture rtl;
