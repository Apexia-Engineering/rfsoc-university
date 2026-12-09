-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- counter: free-running up counter with synchronous reset and enable.
-- RFSoC University, S1 smoke test. The Verilog twin is counter.v.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity counter is
  generic (
    WIDTH : positive := 8
  );
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous, active high
    en    : in    std_logic; -- count when high
    count : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity counter;

architecture rtl of counter is

  signal q : unsigned(WIDTH - 1 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        q <= (others => '0');
      elsif en = '1' then
        q <= q + 1;  -- wraps from all ones to zero
      end if;
    end if;

  end process;

  count <= std_logic_vector(q);

end architecture rtl;
