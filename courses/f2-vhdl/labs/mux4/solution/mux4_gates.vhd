-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mux4_gates: a 4-to-1 multiplexer as one Boolean equation.
-- RFSoC University, F2 module 4 (reference answer).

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

  y <= (d(0) and not sel(1) and not sel(0))
       or (d(1) and not sel(1) and sel(0))
       or (d(2) and sel(1) and not sel(0))
       or (d(3) and sel(1) and sel(0));

end architecture rtl;
