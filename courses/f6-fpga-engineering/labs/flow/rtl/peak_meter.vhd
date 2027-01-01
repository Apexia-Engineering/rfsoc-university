-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- peak_meter: the largest |x| in every window of 2**LOG2_N valid samples.
-- RFSoC University, F6 module 1. peak_valid is high for one clock when a
-- window ends, and peak holds that window's result until the next one.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity peak_meter is
  generic (
    WIDTH  : positive := 16;
    LOG2_N : positive := 4
  );
  port (
    clk        : in    std_logic;
    rst        : in    std_logic;                            -- synchronous, active high
    valid      : in    std_logic;
    x          : in    std_logic_vector(WIDTH - 1 downto 0); -- signed
    peak       : out   std_logic_vector(WIDTH - 1 downto 0); -- unsigned
    peak_valid : out   std_logic
  );
end entity peak_meter;

architecture rtl of peak_meter is

  signal mag   : unsigned(WIDTH - 1 downto 0);
  signal mag_v : std_logic;
  signal best  : unsigned(WIDTH - 1 downto 0);
  signal count : unsigned(LOG2_N - 1 downto 0);

begin

  process (clk)

    variable larger : unsigned(WIDTH - 1 downto 0);

  begin

    if rising_edge(clk) then
      -- Stage 1: the magnitude. -32768 becomes 32768, which fits because mag is unsigned.
      mag   <= unsigned(abs(signed(x)));
      mag_v <= valid;

      -- Stage 2: keep the larger of this sample and the best so far.
      peak_valid <= '0';
      if mag_v = '1' then
        larger := mag when mag > best else best;
        best   <= larger;
        count  <= count + 1;
        if count = 2 ** LOG2_N - 1 then
          peak       <= std_logic_vector(larger);
          peak_valid <= '1';
          best       <= (others => '0');
        end if;
      end if;

      if rst = '1' then
        mag_v      <= '0';
        best       <= (others => '0');
        count      <= (others => '0');
        peak       <= (others => '0');
        peak_valid <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
