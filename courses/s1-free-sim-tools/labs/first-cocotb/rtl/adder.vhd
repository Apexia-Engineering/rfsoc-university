-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- adder: two 4-bit inputs, one 5-bit sum. The circuit for your first cocotb test.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity adder is
  port (
    a   : in    std_logic_vector(3 downto 0);
    b   : in    std_logic_vector(3 downto 0);
    sum : out   std_logic_vector(4 downto 0)
  );
end entity adder;

architecture rtl of adder is

begin

  sum <= std_logic_vector(resize(unsigned(a), 5) + resize(unsigned(b), 5));

end architecture rtl;
