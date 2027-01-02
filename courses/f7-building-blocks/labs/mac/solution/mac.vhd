-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mac: multiply and accumulate, written so that all of it fits inside one DSP48E2.
-- RFSoC University, F7 module 5 (reference answer).
--
--   Each valid clock brings one pair a, b. first marks the first pair of a sum, last the final one.
--   Three clocks after last, out_valid is high for one clock and p is the sum of a * b.
--   Pipeline: a1, b1 (the DSP's input registers), m2 (its multiplier register), acc3 (its output).

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity mac is
  generic (
    A_W : positive := 27; -- at most 27
    B_W : positive := 18  -- at most 18
  );
  port (
    clk       : in    std_logic;
    in_valid  : in    std_logic;
    first     : in    std_logic;
    last      : in    std_logic;
    a         : in    signed(A_W - 1 downto 0);
    b         : in    signed(B_W - 1 downto 0);
    out_valid : out   std_logic;
    p         : out   signed(47 downto 0)
  );
end entity mac;

architecture rtl of mac is

  signal a1   : signed(A_W - 1 downto 0);
  signal b1   : signed(B_W - 1 downto 0);
  signal m2   : signed(A_W + B_W - 1 downto 0);
  signal acc3 : signed(47 downto 0) := (others => '0');
  signal kept : signed(47 downto 0); -- the old sum, or zero when a new one starts

  signal valid1, valid2 : std_logic := '0';
  signal first1, first2 : std_logic := '0';
  signal last1,  last2  : std_logic := '0';

begin

  process (clk)
  begin

    if rising_edge(clk) then
      a1 <= a;
      b1 <= b;
      m2 <= a1 * b1;

      -- the control signals travel beside the data, one register per stage
      valid1 <= in_valid;
      first1 <= first;
      last1  <= last;
      valid2 <= valid1;
      first2 <= first1;
      last2  <= last1;

      out_valid <= valid2 and last2;
      if valid2 = '1' then
        acc3 <= kept + m2; -- one adder: first only hides the old sum
      end if;
    end if;

  end process;

  kept <= (others => '0') when first2 = '1' else
          acc3;
  p    <= acc3;

end architecture rtl;
