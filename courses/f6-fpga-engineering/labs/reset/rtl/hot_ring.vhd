-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- hot_ring: a one-hot state machine at its simplest, one 1 going round four flip-flops.
-- RFSoC University, F6 module 15. Given.
--
-- The reset reaches the four flip-flops at slightly different times, as it does on a
-- routed net. If a clock edge falls in between, some flip-flops are already running
-- and some are still held, and the 1 can vanish for good.

library ieee;
use ieee.std_logic_1164.all;

entity hot_ring is
  generic (
    SKEW_PS : natural := 0 -- simulation only: last arrival minus first
  );
  port (
    clk   : in    std_logic;
    arst  : in    std_logic;
    rst   : out   std_logic; -- what reset_sync gave us
    state : out   std_logic_vector(3 downto 0)
  );
end entity hot_ring;

architecture rtl of hot_ring is

  signal rst_i  : std_logic;
  signal rst_v  : std_logic_vector(3 downto 0);
  signal rst_at : std_logic_vector(3 downto 0);
  signal ring   : std_logic_vector(3 downto 0);

begin

  rst   <= rst_i;
  rst_v <= (others => rst_i);
  state <= ring;

  sync : entity work.reset_sync
    port map (
      clk  => clk,
      arst => arst,
      rst  => rst_i
    );

  net : entity work.skewed_bus
    generic map (
      WIDTH   => 4,
      SKEW_PS => SKEW_PS
    )
    port map (
      d => rst_v,
      q => rst_at
    );

  process (clk, rst_at(0))
  begin

    if rst_at(0) = '1' then
      ring(0) <= '1';
    elsif rising_edge(clk) then
      ring(0) <= ring(3);
    end if;

  end process;

  gen_ff : for i in 1 to 3 generate

    process (clk, rst_at(i))
    begin

      if rst_at(i) = '1' then
        ring(i) <= '0';
      elsif rising_edge(clk) then
        ring(i) <= ring(i - 1);
      end if;

    end process;

  end generate gen_ff;

end architecture rtl;
