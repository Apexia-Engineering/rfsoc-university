-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mux4_gates: a 4-to-1 multiplexer as one Boolean equation.
-- RFSoC University, F2 module 4.
--
-- Your turn: replace the line below with one assignment that uses only
-- and, or and not on the bits of d and sel. No when, no select.

library ieee;
use ieee.std_logic_1164.all;

entity mux4_gates is
  port (
    d   : in    std_logic_vector(3 downto 0);
    sel : in    std_logic_vector(1 downto 0);
    y   : out   std_logic
  );
end entity mux4_gates;

architecture rtl of mux4_gates is

begin

  y <= '0'; -- TODO

end architecture rtl;
