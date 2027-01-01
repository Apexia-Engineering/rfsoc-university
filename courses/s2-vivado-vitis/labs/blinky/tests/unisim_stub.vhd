-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Stand-ins for two AMD primitives, so GHDL can run the board top level. Compile it into a
-- library named unisim. Simulation only: Vivado uses its own.

library ieee;
  use ieee.std_logic_1164.all;

package vcomponents is

  component ibufds is
    port (
      i  : in    std_logic;
      ib : in    std_logic;
      o  : out   std_logic
    );
  end component ibufds;

  component bufg is
    port (
      i : in    std_logic;
      o : out   std_logic
    );
  end component bufg;

end package vcomponents;

library ieee;
  use ieee.std_logic_1164.all;

entity ibufds is
  port (
    i  : in    std_logic;
    ib : in    std_logic;
    o  : out   std_logic
  );
end entity ibufds;

architecture sim of ibufds is

begin

  -- Like the real buffer: i and ib must disagree. If they do not, the output is unknown.
  o <= i when (i xor ib) = '1' else
       'X';

end architecture sim;

library ieee;
  use ieee.std_logic_1164.all;

entity bufg is
  port (
    i : in    std_logic;
    o : out   std_logic
  );
end entity bufg;

architecture sim of bufg is

begin

  o <= i;

end architecture sim;
