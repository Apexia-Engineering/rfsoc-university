-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- operator_facts: every operator result that F2 module 6 states, checked.
-- If a line here fails, the lesson is wrong, not GHDL.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity operator_facts is
end entity operator_facts;

architecture sim of operator_facts is

begin

  process is

    procedure check (
      ok   : boolean;
      what : string
    ) is
    begin

      assert ok
        report "operator fact is wrong: " & what
        severity error;

    end procedure check;

    constant BITS   : bit_vector(3 downto 0) := "1011";
    constant JOINED : std_logic_vector       := "10" & "011";

  begin

    -- mod takes the sign of the right operand, rem the sign of the left.
    -- A sign binds more loosely than mod and rem, so negative operands need
    -- parentheses: -7 mod 3 means -(7 mod 3).
    check((-7) mod 3 = 2, "(-7) mod 3 = 2");
    check(-7 mod 3 = -1, "-7 mod 3 = -(7 mod 3) = -1");
    check(7 mod 3 = 1, "7 mod 3 = 1");
    check(7 mod (-3) = -2, "7 mod (-3) = -2");
    check((-7) rem 3 = -1, "(-7) rem 3 = -1");
    check(7 rem (-3) = 1, "7 rem (-3) = 1");
    check((-7) / 2 = -3, "(-7) / 2 = -3 (division truncates toward zero)");

    -- The shift and rotate operators on a bit_vector.
    check((BITS sll 1) = "0110", "1011 sll 1 = 0110");
    check((BITS srl 1) = "0101", "1011 srl 1 = 0101");
    check((BITS rol 1) = "0111", "1011 rol 1 = 0111");
    check((BITS ror 1) = "1101", "1011 ror 1 = 1101");

    -- numeric_std: shift_right copies the sign bit of a signed value.
    check(shift_right(signed'("1100"), 1) = "1110", "shift_right(signed 1100, 1) = 1110");
    check(shift_right(unsigned'("1100"), 1) = "0110", "shift_right(unsigned 1100, 1) = 0110");
    check(to_integer(shift_right(to_signed(-6, 4), 1)) = -3, "-6 shifted right once is -3");

    -- Concatenation adds lengths.
    check(JOINED = "10011", "10 & 011 = 10011");
    check(JOINED'length = 5, "10 & 011 has length 5");

    -- Exponent and absolute value.
    check(2 ** 5 = 32, "2 ** 5 = 32");
    check(abs (-3) = 3, "abs -3 = 3");

    -- Comparing raw vectors is dictionary order, not numeric order.
    check(std_logic_vector'("0100") < std_logic_vector'("1"), "0100 < 1 as std_logic_vector");
    check(not (unsigned'("0100") < unsigned'("1")), "0100 < 1 is false as unsigned");

    -- Unsigned addition wraps at the width of the result.
    check(unsigned'("1111") + 1 = "0000", "1111 + 1 = 0000 in 4 bits");

    report "operator_facts PASS";
    wait;

  end process;

end architecture sim;
