-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- toggle_edge: the receiving half of a pulse crossing. Each flip of toggle becomes
-- one pulse. RFSoC University, F6 module 9, timing puzzle.

library ieee;
use ieee.std_logic_1164.all;

entity toggle_edge is
  port (
    clk    : in    std_logic;
    toggle : in    std_logic; -- from another clock
    sync1  : out   std_logic;
    sync2  : out   std_logic;
    pulse  : out   std_logic
  );
end entity toggle_edge;

architecture rtl of toggle_edge is

  signal s1 : std_logic := '0';
  signal s2 : std_logic := '0';
  signal s3 : std_logic := '0';

begin

  process (clk)
  begin

    if rising_edge(clk) then
      s1 <= toggle;
      s2 <= s1;
      s3 <= s2;
    end if;

  end process;

  sync1 <= s1;
  sync2 <= s2;
  pulse <= s2 xor s3;

end architecture rtl;
