-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_compare: a comparator whose inputs get their first values at 10 ns.
-- F2 module 14, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_compare is
end entity tb_compare;

architecture sim of tb_compare is

  signal a  : std_logic_vector(7 downto 0);
  signal b  : std_logic_vector(7 downto 0);
  signal lt : std_logic;

begin

  dut : entity work.comparator
    generic map (
      WIDTH => 8
    )
    port map (
      a  => a,
      b  => b,
      lt => lt,
      eq => open,
      gt => open
    );

  process is
  begin

    wait for 10 ns;

    for i in 0 to 255 loop

      a <= std_logic_vector(to_unsigned(i, 8));
      b <= std_logic_vector(to_unsigned(100, 8));
      wait for 10 ns;
      assert (lt = '1') = (i < 100)
        report "lt is wrong for a = " & to_string(i)
        severity error;

    end loop;

    report "tb_compare PASS, 256 values of a";
    wait;

  end process;

end architecture sim;
