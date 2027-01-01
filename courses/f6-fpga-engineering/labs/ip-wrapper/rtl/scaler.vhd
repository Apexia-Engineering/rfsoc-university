-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- scaler: multiply each sample by a gain, and keep its valid bit and its channel
-- number beside it. RFSoC University, F6 module 6.
-- STARTER: right for the core as it was first configured, and for no other.

library ieee;
use ieee.std_logic_1164.all;

entity scaler is
  generic (
    LATENCY : positive := 3 -- the latency the core is configured with
  );
  port (
    clk       : in    std_logic;
    in_valid  : in    std_logic;
    in_ch     : in    std_logic_vector(2 downto 0);
    x         : in    std_logic_vector(15 downto 0);
    gain      : in    std_logic_vector(15 downto 0);
    out_valid : out   std_logic;
    out_ch    : out   std_logic_vector(2 downto 0);
    y         : out   std_logic_vector(31 downto 0)
  );
end entity scaler;

architecture rtl of scaler is

  signal v1,  v2  : std_logic := '0';
  signal ch1, ch2 : std_logic_vector(2 downto 0);

begin

  core : entity work.mult_core
    generic map (
      LATENCY => LATENCY
    )
    port map (
      clk => clk,
      a   => x,
      b   => gain,
      p   => y
    );

  process (clk)
  begin

    if rising_edge(clk) then
      v1        <= in_valid;
      ch1       <= in_ch;
      v2        <= v1;
      ch2       <= ch1;
      out_valid <= v2;
      out_ch    <= ch2;
    end if;

  end process;

end architecture rtl;
