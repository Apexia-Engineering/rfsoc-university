-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_par4: the 31-tap filter at four samples per clock.
-- The data bus carries four consecutive samples, the oldest in the low bits, as
-- the RF data converter delivers them.
-- RFSoC University, F8 module 6. Reference answer.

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

  constant DEPTH   : integer := N_TAPS + P - 1; -- the oldest lane's window starts P-1 samples back
  constant LATENCY : integer := 8;

  type history_t is array(0 to DEPTH - 1) of std_logic_vector(15 downto 0);

  signal hist  : history_t; -- hist(0) is the newest sample of all
  signal valid : std_logic_vector(LATENCY - 1 downto 0);

begin

  -- One shared history. Each clock, every sample moves back by P places.
  history : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        hist  <= (others => (others => '0'));
        valid <= (others => '0');
      else
        if s_valid = '1' then

          for i in 0 to P - 1 loop

            hist(P - 1 - i) <= s_data(16 * i + 15 downto 16 * i);

          end loop;

          hist(P to DEPTH - 1) <= hist(0 to DEPTH - 1 - P);
        end if;
        valid <= valid(LATENCY - 2 downto 0) & s_valid;
      end if;
    end if;

  end process history;

  -- Lane j produces the output for input j of the beat, so its window starts
  -- at that sample: P-1-j places back from the newest.

  g_lane : for j in 0 to P - 1 generate

    signal window : std_logic_vector(N_TAPS * 16 - 1 downto 0);
    signal y      : signed(15 downto 0);

  begin

    g_tap : for k in 0 to N_TAPS - 1 generate

      window(16 * k + 15 downto 16 * k) <= hist(P - 1 - j + k);

    end generate g_tap;

    core : entity work.fir_core
      port map (
        clk    => clk,
        window => window,
        y      => y
      );

    m_data(16 * j + 15 downto 16 * j) <= std_logic_vector(y);

  end generate g_lane;

  m_valid <= valid(LATENCY - 1);

end architecture rtl;
