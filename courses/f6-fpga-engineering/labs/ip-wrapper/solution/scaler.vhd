-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- scaler: multiply each sample by a gain, and keep its valid bit and its channel
-- number beside it. RFSoC University, F6 module 6.
-- Reference answer: the delay beside the core follows the core's own setting.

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

  -- One word for everything that travels beside the data: the valid bit, then the channel.

  type side_t is array(1 to LATENCY) of std_logic_vector(3 downto 0);

  signal side : side_t := (others => (others => '0'));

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
      side(1) <= in_valid & in_ch;

      for i in 2 to LATENCY loop

        side(i) <= side(i - 1);

      end loop;

    end if;

  end process;

  out_valid <= side(LATENCY)(3);
  out_ch    <= side(LATENCY)(2 downto 0);

end architecture rtl;
