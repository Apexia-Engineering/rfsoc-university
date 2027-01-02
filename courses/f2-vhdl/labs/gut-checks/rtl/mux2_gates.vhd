-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mux2_gates: a 2-to-1 multiplexer drawn as an inverter, two ANDs and an OR.
-- F2 module 4, gut check. Nothing is wrong with it.

library ieee;
use ieee.std_logic_1164.all;

entity mux2_gates is
  port (
    a   : in    std_logic;
    b   : in    std_logic;
    sel : in    std_logic;
    y   : out   std_logic
  );
end entity mux2_gates;

architecture rtl of mux2_gates is

  signal nsel : std_logic;

begin

  nsel <= not sel;
  y    <= (a and sel) or (b and nsel);

end architecture rtl;
