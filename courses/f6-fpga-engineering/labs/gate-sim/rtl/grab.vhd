-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- grab: remember d from the moment strobe goes high, until the next time it does.
-- RFSoC University, F6 module 3. STARTER: it passes at RTL and fails as gates.

library ieee;
use ieee.std_logic_1164.all;

entity grab is
  port (
    clk    : in    std_logic;
    strobe : in    std_logic; -- synchronous to clk, high for one or more clocks
    d      : in    std_logic_vector(7 downto 0);
    q      : out   std_logic_vector(7 downto 0)
  );
end entity grab;

architecture rtl of grab is

begin

  process (strobe)
  begin

    if strobe = '1' then
      q <= d;
    end if;

  end process;

end architecture rtl;
