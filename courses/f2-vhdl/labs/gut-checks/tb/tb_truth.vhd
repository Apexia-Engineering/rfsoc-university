-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_truth: prints the truth table of majority3. F2 module 3, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_truth is
end entity tb_truth;

architecture sim of tb_truth is

  signal v : std_logic_vector(2 downto 0);
  signal y : std_logic;

begin

  dut : entity work.majority3
    port map (
      a => v(2),
      b => v(1),
      c => v(0),
      y => y
    );

  process is
  begin

    write(output, "a b c   y" & LF);

    for i in 0 to 7 loop

      v <= std_logic_vector(to_unsigned(i, 3));
      wait for 10 ns;
      write(output, to_string(v(2)) & " " & to_string(v(1)) & " " & to_string(v(0)) & "   " & to_string(y) & LF);

    end loop;

    wait;

  end process;

end architecture sim;
