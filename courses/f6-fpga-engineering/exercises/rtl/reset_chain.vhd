-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reset_chain: a reset synchronizer with three stages. RFSoC University, F6 module
-- 15, timing puzzle.

library ieee;
use ieee.std_logic_1164.all;

entity reset_chain is
  port (
    clk   : in    std_logic;
    arst  : in    std_logic;
    first : out   std_logic;
    rst   : out   std_logic
  );
end entity reset_chain;

architecture rtl of reset_chain is

  signal chain : std_logic_vector(2 downto 0) := "111";

begin

  process (clk, arst)
  begin

    if arst = '1' then
      chain <= "111";
    elsif rising_edge(clk) then
      chain <= chain(1 downto 0) & '0';
    end if;

  end process;

  first <= chain(0);
  rst   <= chain(2);

end architecture rtl;
