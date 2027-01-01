-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_adder4: all 512 inputs, the first wrong sums, and how far off they are.
-- F2 module 10, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_adder4 is
end entity tb_adder4;

architecture sim of tb_adder4 is

  signal a    : std_logic_vector(3 downto 0);
  signal b    : std_logic_vector(3 downto 0);
  signal cin  : std_logic;
  signal sum  : std_logic_vector(3 downto 0);
  signal cout : std_logic;

begin

  dut : entity work.adder4
    port map (
      a    => a,
      b    => b,
      cin  => cin,
      sum  => sum,
      cout => cout
    );

  process is

    variable v     : unsigned(8 downto 0);
    variable want  : natural;
    variable got   : natural;
    variable wrong : natural := 0;

  begin

    write(output, " a + b + cin   expected   got" & LF);

    for i in 0 to 511 loop

      v    := to_unsigned(i, 9);
      a    <= std_logic_vector(v(8 downto 5));
      b    <= std_logic_vector(v(4 downto 1));
      cin  <= v(0);
      wait for 1 ns;
      want := to_integer(v(8 downto 5)) + to_integer(v(4 downto 1)) + to_integer(v(0 downto 0));
      got  := to_integer(unsigned'(cout & unsigned(sum)));

      if got /= want then
        wrong := wrong + 1;
        if wrong = 1 or wrong = 2 or wrong = 20 or wrong = 50 or wrong = 120 then
          write(output, justify(to_string(to_integer(v(8 downto 5))), right, 2) & " + "
                & justify(to_string(to_integer(v(4 downto 1))), right, 2) & " + " & to_string(v(0))
                & justify(to_string(want), right, 11) & justify(to_string(got), right, 7) & LF);
        end if;
        assert want - got = 4
          report "a different error: " & to_string(want - got)
          severity error;
      end if;

    end loop;

    write(output, to_string(wrong) & " of 512 sums wrong" & LF);
    wait;

  end process;

end architecture sim;
