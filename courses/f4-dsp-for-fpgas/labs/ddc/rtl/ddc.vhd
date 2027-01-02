-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ddc: real 307.2 MSPS in, complex 19.2 MSPS out, tuned by phase_inc.
-- RFSoC University, F4 module 11. This file is given: the work is in the blocks.
--
-- Hold rst high for at least 32 clocks (see fir_decim2).

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ddc is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    phase_inc : in    unsigned(31 downto 0); -- f / 307.2 MHz * 2^32
    in_valid  : in    std_logic;
    x         : in    signed(15 downto 0);   -- Q1.15
    out_valid : out   std_logic;
    i         : out   signed(15 downto 0);   -- Q1.15
    q         : out   signed(15 downto 0)
  );
end entity ddc;

architecture rtl of ddc is

  type delay_t is array(0 to 2) of signed(15 downto 0);

  signal x_d                      : delay_t; -- wait for the NCO, which takes 3 clocks
  signal nco_valid,   mix_valid   : std_logic;
  signal cic_valid_i, cic_valid_q : std_logic;
  signal fir_valid_i, fir_valid_q : std_logic;
  signal cosine,      sine        : signed(17 downto 0);
  signal mix_i,       mix_q       : signed(17 downto 0);
  signal cic_i,       cic_q       : signed(17 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      x_d <= x & x_d(0 to 1);
    end if;

  end process;

  u_nco : entity work.nco
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => in_valid,
      phase_inc => phase_inc,
      out_valid => nco_valid,
      cosine    => cosine,
      sine      => sine
    );

  u_mixer : entity work.mixer
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => nco_valid,
      x         => x_d(2),
      cosine    => cosine,
      sine      => sine,
      out_valid => mix_valid,
      i         => mix_i,
      q         => mix_q
    );

  u_cic_i : entity work.cic_decim
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => mix_valid,
      x         => mix_i,
      out_valid => cic_valid_i,
      y         => cic_i
    );

  u_cic_q : entity work.cic_decim
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => mix_valid,
      x         => mix_q,
      out_valid => cic_valid_q,
      y         => cic_q
    );

  u_fir_i : entity work.fir_decim2
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => cic_valid_i,
      x         => cic_i,
      out_valid => fir_valid_i,
      y         => i
    );

  u_fir_q : entity work.fir_decim2
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => cic_valid_q,
      x         => cic_q,
      out_valid => fir_valid_q,
      y         => q
    );

  out_valid <= fir_valid_i and fir_valid_q;

end architecture rtl;
