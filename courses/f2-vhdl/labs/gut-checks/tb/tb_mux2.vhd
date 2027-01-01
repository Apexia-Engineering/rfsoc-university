-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_mux2: a = b = '1' while sel goes from '1' to '0', and a monitor that
-- prints every change of y. F2 module 4, gut check.

library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;

entity tb_mux2 is
end entity tb_mux2;

architecture sim of tb_mux2 is

  signal a   : std_logic := '0';
  signal b   : std_logic := '0';
  signal sel : std_logic := '1';
  signal y   : std_logic;

begin

  dut : entity work.mux2_gates
    port map (
      a   => a,
      b   => b,
      sel => sel,
      y   => y
    );

  a   <= '1' after 10 ns;
  b   <= '1' after 10 ns;
  sel <= '0' after 20 ns;

  monitor : process is
  begin

    wait on y;
    write(output, "at " & to_string(now, ns) & "  y = '" & to_string(y) & "'" & LF);

  end process monitor;

end architecture sim;
