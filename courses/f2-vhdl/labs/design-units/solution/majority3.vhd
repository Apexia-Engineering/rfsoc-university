-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- majority3: y is '1' when at least two of a, b and c are '1'.
-- RFSoC University, F2 module 3 (reference answer).

library ieee;
use ieee.std_logic_1164.all;

entity majority3 is
  port (
    a : in    std_logic;
    b : in    std_logic;
    c : in    std_logic;
    y : out   std_logic
  );
end entity majority3;

architecture rtl of majority3 is

begin

  y <= (a and b) or (a and c) or (b and c);

end architecture rtl;
