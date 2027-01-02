-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_mux4: steps sel through 00 to 11 twice and prints y. F2 module 4, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_mux4 is
end entity tb_mux4;

architecture sim of tb_mux4 is

  signal d   : std_logic_vector(3 downto 0);
  signal sel : std_logic_vector(1 downto 0);
  signal y   : std_logic;

begin

  dut : entity work.mux4_when
    port map (
      d   => d,
      sel => sel,
      y   => y
    );

  process is
  begin

    write(output, " time   d     sel   y" & LF);
    d <= "1010";

    for i in 0 to 7 loop

      if i = 4 then
        d <= "0010";
      end if;

      sel <= std_logic_vector(to_unsigned(i mod 4, 2));
      wait for 10 ns;
      write(output, justify(to_string(now - 10 ns, ns), right, 5) & "  " & to_string(d) & "  " & to_string(sel)
            & "    " & to_string(y) & LF);

    end loop;

    wait;

  end process;

end architecture sim;
