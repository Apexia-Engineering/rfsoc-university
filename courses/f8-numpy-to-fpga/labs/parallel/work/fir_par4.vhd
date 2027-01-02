-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_par4: the 31-tap filter at four samples per clock.
-- The data bus carries four consecutive samples, the oldest in the low bits, as
-- the RF data converter delivers them.
-- RFSoC University, F8 module 6.
--
-- Your turn. This version gives each lane a delay line of its own, which is what
-- most people write first. It has the right number of multipliers, it accepts
-- four samples per clock, and it computes the wrong thing.
--   1. Work out on paper which 31 samples the output for input j of a beat needs.
--   2. Replace the four delay lines with one shared history that is long enough
--      for every lane, and moves by P places per beat.
--   3. Give lane j its window from that history.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_coefs_pkg.all;

entity fir_par4 is
  generic (
    P : integer := 4 -- samples per clock
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic;
    s_data  : in    std_logic_vector(P * 16 - 1 downto 0);
    m_valid : out   std_logic;
    m_data  : out   std_logic_vector(P * 16 - 1 downto 0)
  );
end entity fir_par4;

architecture rtl of fir_par4 is

  constant LATENCY : integer := 8;

  signal valid : std_logic_vector(LATENCY - 1 downto 0);

begin

  g_lane : for j in 0 to P - 1 generate

    type history_t is array(0 to N_TAPS - 1) of std_logic_vector(15 downto 0);

    signal hist   : history_t; -- TODO: one history for all lanes
    signal window : std_logic_vector(N_TAPS * 16 - 1 downto 0);
    signal y      : signed(15 downto 0);

  begin

    history : process (clk)
    begin

      if rising_edge(clk) then
        if rst = '1' then
          hist <= (others => (others => '0'));
        elsif s_valid = '1' then
          hist <= s_data(16 * j + 15 downto 16 * j) & hist(0 to N_TAPS - 2);
        end if;
      end if;

    end process history;

    g_tap : for k in 0 to N_TAPS - 1 generate

      window(16 * k + 15 downto 16 * k) <= hist(k); -- TODO: which 31 samples does lane j need?

    end generate g_tap;

    core : entity work.fir_core
      port map (
        clk    => clk,
        window => window,
        y      => y
      );

    m_data(16 * j + 15 downto 16 * j) <= std_logic_vector(y);

  end generate g_lane;

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        valid <= (others => '0');
      else
        valid <= valid(LATENCY - 2 downto 0) & s_valid;
      end if;
    end if;

  end process;

  m_valid <= valid(LATENCY - 1);

end architecture rtl;
