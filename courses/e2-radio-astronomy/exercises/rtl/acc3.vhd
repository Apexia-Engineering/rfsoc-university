-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Add up three valid values, present the sum for one clock, and go on without a gap.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity acc3 is
  port (
    clk   : in    std_logic;
    rst   : in    std_logic;
    valid : in    std_logic;
    d     : in    std_logic_vector(3 downto 0);
    dump  : out   std_logic;
    q     : out   std_logic_vector(5 downto 0)
  );
end entity acc3;

architecture rtl of acc3 is

  signal acc : unsigned(5 downto 0) := (others => '0');
  signal n   : integer range 0 to 2 := 0;

begin

  main : process (clk)

    variable sum : unsigned(5 downto 0);

  begin

    if rising_edge(clk) then
      dump <= '0';
      if valid = '1' then
        -- The first value replaces the old sum. The others add to it.
        if n = 0 then
          sum := resize(unsigned(d), 6);
        else
          sum := acc + unsigned(d);
        end if;
        acc <= sum;

        if n = 2 then
          n    <= 0;
          dump <= '1';
          q    <= std_logic_vector(sum);
        else
          n <= n + 1;
        end if;
      end if;

      if rst = '1' then
        n    <= 0;
        dump <= '0';
        q    <= (others => '0');
      end if;
    end if;

  end process main;

end architecture rtl;
