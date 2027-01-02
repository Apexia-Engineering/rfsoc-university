-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_alu_wrap: op 000 and 001 near the ends of 8 bits. F2 module 6, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_alu_wrap is
end entity tb_alu_wrap;

architecture sim of tb_alu_wrap is

  signal a  : std_logic_vector(7 downto 0);
  signal b  : std_logic_vector(7 downto 0);
  signal op : std_logic_vector(2 downto 0);
  signal y  : std_logic_vector(7 downto 0);

begin

  dut : entity work.alu8
    port map (
      a  => a,
      b  => b,
      op => op,
      y  => y
    );

  process is

    procedure row (
      x    : natural;
      z    : natural;
      code : std_logic_vector(2 downto 0);
      sign : character
    ) is
    begin

      a  <= std_logic_vector(to_unsigned(x, 8));
      b  <= std_logic_vector(to_unsigned(z, 8));
      op <= code;
      wait for 10 ns;
      write(output, "op " & to_string(op) & ":  " & justify(to_string(x), right, 3) & " " & sign & " "
            & justify(to_string(z), right, 3) & " = " & justify(to_string(to_integer(unsigned(y))), right, 3) & LF);

    end procedure row;

  begin

    row(20, 30, "000", '+');
    row(200, 100, "000", '+');
    row(7, 5, "001", '-');
    row(5, 7, "001", '-');
    wait;

  end process;

end architecture sim;
