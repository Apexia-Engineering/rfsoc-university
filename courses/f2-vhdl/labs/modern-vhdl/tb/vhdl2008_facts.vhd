-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- vhdl2008_facts: every VHDL-2008 feature that F2 module 15 shows, checked by
-- GHDL. If a line here fails, the lesson is wrong.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

-- An entity that reads its own output port: legal from VHDL-2008 on.

entity toggler is
  port (
    clk : in    std_logic;
    rst : in    std_logic;
    q   : out   std_logic
  );
end entity toggler;

architecture rtl of toggler is

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        q <= '0';
      else
        q <= not q; -- before 2008, reading q needed an internal signal
      end if;
    end if;

  end process;

end architecture rtl;

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity vhdl2008_facts is
end entity vhdl2008_facts;

architecture sim of vhdl2008_facts is

  signal clk : std_logic := '0';
  signal rst : std_logic := '1';
  signal q   : std_logic;

  -- case? matches '-' in a choice as "don't care".

  function first_one (
    v : std_logic_vector(3 downto 0)
  ) return natural is
  begin

    case ? v is

      when "1---" =>

        return 3;

      when "01--" =>

        return 2;

      when "001-" =>

        return 1;

      when others =>

        return 0;

    end case?;

  end function first_one;

begin

  flop : entity work.toggler
    port map (
      clk => clk,
      rst => rst,
      q   => q
    );

  process is

    procedure check (
      ok   : boolean;
      what : string
    ) is
    begin

      assert ok
        report "VHDL-2008 fact is wrong: " & what
        severity error;

    end procedure check;

    variable y : std_logic;

  begin

    -- Matching equality: '-' matches anything, and the result is a std_ulogic.
    check(("1-0" ?= std_logic_vector'("110")) = '1', "1-0 ?= 110 is '1'");
    check(("1-0" ?= std_logic_vector'("111")) = '0', "1-0 ?= 111 is '0'");

    -- Unary reduction operators.
    check((xor std_logic_vector'("1011")) = '1', "xor 1011 = '1' (odd number of ones)");
    check((and std_logic_vector'("111")) = '1', "and 111 = '1'");
    check((or std_logic_vector'("000")) = '0', "or 000 = '0'");

    -- case? with don't-care choices.
    check(first_one("0110") = 2, "first_one(0110) = 2");
    check(first_one("1001") = 3, "first_one(1001) = 3");

    -- A conditional assignment inside a process.
    y := '1' when first_one("0010") = 1 else '0';
    check(y = '1', "conditional variable assignment in a process");

    -- Bit-string literals with a width and a sign.
    check(std_logic_vector'(8SX"F") = "11111111", "8SX""F"" = 11111111 (sign-extended)");
    check(std_logic_vector'(8UX"F") = "00001111", "8UX""F"" = 00001111 (zero-extended)");

    -- to_string and to_hstring are built in.
    check(to_hstring(std_logic_vector'(x"A5")) = "A5", "to_hstring(x""A5"") = ""A5""");
    check(to_string(std_logic_vector'("0101")) = "0101", "to_string(0101) = ""0101""");

    -- maximum and minimum are predefined.
    check(maximum(3, 7) = 7, "maximum(3, 7) = 7");

    -- The toggler reads its own output: q flips at each rising edge.
    clk <= '1';                                                                           -- one edge with reset: q = '0'
    wait for 5 ns;
    clk <= '0';
    wait for 5 ns;
    rst <= '0';

    for i in 1 to 3 loop

      clk <= '1';
      wait for 5 ns;
      clk <= '0';
      wait for 5 ns;

    end loop;

    check(q = '1', "toggler: q is '1' after three edges");

    report "vhdl2008_facts PASS";
    std.env.finish;                                                                       -- end the simulation from VHDL

  end process;

end architecture sim;
