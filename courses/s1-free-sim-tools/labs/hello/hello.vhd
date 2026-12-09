-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- The smallest VHDL design that proves GHDL can analyze, elaborate and run.

entity hello is
end entity hello;

architecture sim of hello is

begin

  greet : process is
  begin

    report "GHDL works";
    wait;

  end process greet;

end architecture sim;
