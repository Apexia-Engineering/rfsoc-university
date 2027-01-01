-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A reset bridge with two flip-flops, for a timing puzzle in 120 module 8.

library ieee;
  use ieee.std_logic_1164.all;

entity rst_release is
  port (
    clk     : in    std_logic;
    good_n  : in    std_logic;
    s1      : out   std_logic;
    aresetn : out   std_logic
  );
end entity rst_release;

architecture rtl of rst_release is

begin

  process (clk, good_n)
  begin

    if good_n = '0' then
      s1      <= '0';
      aresetn <= '0';
    elsif rising_edge(clk) then
      s1      <= '1';
      aresetn <= s1;
    end if;

  end process;

end architecture rtl;
