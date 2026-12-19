-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- adder4: a 4-bit ripple-carry adder built from four full_adder instances.
-- RFSoC University, F2 module 10 (reference answer).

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

  fa1 : entity work.full_adder
    port map (
      a    => a(1),
      b    => b(1),
      cin  => carry(1),
      s    => sum(1),
      cout => carry(2)
    );

  fa2 : entity work.full_adder
    port map (
      a    => a(2),
      b    => b(2),
      cin  => carry(2),
      s    => sum(2),
      cout => carry(3)
    );

  fa3 : entity work.full_adder
    port map (
      a    => a(3),
      b    => b(3),
      cin  => carry(3),
      s    => sum(3),
      cout => carry(4)
    );

  cout <= carry(4);

end architecture structural;
