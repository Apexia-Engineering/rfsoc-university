-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_alu_op: changes op while a and b stand still. F2 module 5, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_alu_op is
end entity tb_alu_op;

architecture sim of tb_alu_op is

  signal a  : std_logic_vector(7 downto 0) := x"0C";
  signal b  : std_logic_vector(7 downto 0) := x"05";
  signal op : std_logic_vector(2 downto 0) := "000";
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
      want : natural
    ) is
    begin

      wait for 1 ns;
      write(output, justify(to_string(now - 1 ns, ns), right, 5) & "   " & to_string(op)
            & justify(to_string(to_integer(unsigned(a))), right, 5)
            & justify(to_string(to_integer(unsigned(b))), right, 4)
            & justify(to_string(to_integer(unsigned(y))), right, 5)
            & justify(to_string(want), right, 9) & LF);
      wait for 9 ns;

    end procedure row;

  begin

    write(output, " time    op    a   b    y   table says" & LF);
    row(17);
    op <= "001";
    row(7);
    op <= "010";
    row(4);
    b  <= x"06";
    row(4);
    op <= "011";
    row(14);
    wait;

  end process;

end architecture sim;
