-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- nco: a 32-bit phase accumulator and a quarter-wave sine table, read twice for cos
-- and sin. Three clocks from accumulator to output. RFSoC University, F4 module 5.
--
-- The table holds only the first quarter of a sine, 256 steps. Write the folding:
--   1. addr_s and addr_c: in quadrants 1 and 3 (the second-highest phase bit is 1)
--      the table runs backwards.
--   2. neg_s and neg_c: in quadrants 2 and 3 (the highest phase bit is 1) the
--      output is negative.
-- Right now both are ignored, so the output is four copies of the first quarter.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity nco is
  port (
    clk : in    std_logic;
    rst : in    std_logic;
    ftw : in    unsigned(31 downto 0); -- output frequency = ftw * fclk / 2**32
    cos : out   signed(15 downto 0);
    sin : out   signed(15 downto 0)
  );
end entity nco;

architecture rtl of nco is

  signal acc              : unsigned(31 downto 0);
  signal phase_s, phase_c : unsigned(9 downto 0);         -- the top 10 bits; the other 22 are the truncation
  signal addr_s,  addr_c  : unsigned(7 downto 0);
  signal mag_s,   mag_c   : unsigned(14 downto 0);
  signal neg_s,   neg_c   : std_logic_vector(1 downto 0); -- sign, delayed to meet the table's output

begin

  phase_s <= acc(31 downto 22);
  phase_c <= acc(31 downto 22) + 256; -- a cosine is a sine a quarter turn ahead

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        acc <= (others => '0');
      else
        acc <= acc + ftw;
      end if;

      addr_s <= phase_s(7 downto 0); -- your folding
      addr_c <= phase_c(7 downto 0);

      -- Quadrants 2 and 3 are the negative half.
      neg_s <= neg_s(0) & '0';
      neg_c <= neg_c(0) & '0';

      if neg_s(1) = '1' then
        sin <= -signed('0' & mag_s);
      else
        sin <= signed('0' & mag_s);
      end if;
      if neg_c(1) = '1' then
        cos <= -signed('0' & mag_c);
      else
        cos <= signed('0' & mag_c);
      end if;
    end if;

  end process;

  table_s : entity work.quarter_sine
    port map (
      clk  => clk,
      addr => addr_s,
      data => mag_s
    );

  table_c : entity work.quarter_sine
    port map (
      clk  => clk,
      addr => addr_c,
      data => mag_c
    );

end architecture rtl;
