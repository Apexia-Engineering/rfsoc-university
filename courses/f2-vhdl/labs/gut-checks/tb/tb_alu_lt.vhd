-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_alu_lt: op 111, "a < b as signed numbers", on six pairs. F2 module 6, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_alu_lt is
end entity tb_alu_lt;

architecture sim of tb_alu_lt is

  type pairs_t is array(natural range <>, natural range <>) of integer;

  constant PAIRS : pairs_t := ((3, 5), (5, 3), (-5, -3), (-3, -5), (-3, 5), (100, -100));

  signal a : std_logic_vector(7 downto 0);
  signal b : std_logic_vector(7 downto 0);
  signal y : std_logic_vector(7 downto 0);

begin

  dut : entity work.alu8
    port map (
      a  => a,
      b  => b,
      op => "111",
      y  => y
    );

  process is
  begin

    write(output, "    a     b   a < b" & LF);

    for i in PAIRS'range(1) loop

      a <= std_logic_vector(to_signed(PAIRS(i, 0), 8));
      b <= std_logic_vector(to_signed(PAIRS(i, 1), 8));
      wait for 10 ns;
      write(output, justify(to_string(PAIRS(i, 0)), right, 5) & justify(to_string(PAIRS(i, 1)), right, 6)
            & justify(to_string(to_integer(unsigned(y))), right, 6) & LF);

    end loop;

    wait;

  end process;

end architecture sim;
