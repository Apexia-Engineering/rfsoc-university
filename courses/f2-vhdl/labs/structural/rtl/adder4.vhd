-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- adder4: a 4-bit ripple-carry adder built from four full_adder instances.
-- RFSoC University, F2 module 10.
--
-- Your turn. fa0 is wired up. Add fa1, fa2 and fa3 the same way, with named
-- association (formal => actual), so that each carry out feeds the next carry
-- in. Then connect carry(4) to cout.

library ieee;
use ieee.std_logic_1164.all;

entity adder4 is
  port (
    a    : in    std_logic_vector(3 downto 0);
    b    : in    std_logic_vector(3 downto 0);
    cin  : in    std_logic;
    sum  : out   std_logic_vector(3 downto 0);
    cout : out   std_logic
  );
end entity adder4;

architecture structural of adder4 is

  -- carry(i) is the carry into bit i; carry(4) is the carry out.
  signal carry : std_logic_vector(4 downto 0);

begin

  carry(0) <= cin;

  fa0 : entity work.full_adder
    port map (
      a    => a(0),
      b    => b(0),
      cin  => carry(0),
      s    => sum(0),
      cout => carry(1)
    );

  -- TODO: fa1, fa2 and fa3

  sum(3 downto 1) <= (others => '0'); -- TODO: remove once fa1 to fa3 drive these
  cout            <= '0';             -- TODO: carry(4)

end architecture structural;
