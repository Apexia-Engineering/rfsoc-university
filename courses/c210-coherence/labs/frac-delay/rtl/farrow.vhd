-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Farrow fractional delay on one real stream: in_x leaves delayed by FARROW_N / 2 + mu samples,
-- with a new mu for every sample if you like. Use two of them for I and Q.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.farrow_pkg.all;

entity farrow is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    in_x      : in    signed(15 downto 0);
    in_mu     : in    signed(15 downto 0);
    out_valid : out   std_logic;
    out_y     : out   signed(15 downto 0)
  );
end entity farrow;

architecture rtl of farrow is

  signal b_valid : std_logic;
  signal b       : std_logic_vector((FARROW_P + 1) * 24 - 1 downto 0);
  signal b_mu    : signed(15 downto 0);

begin

  u_branches : entity work.farrow_branches
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => in_valid,
      in_x      => in_x,
      in_mu     => in_mu,
      out_valid => b_valid,
      out_b     => b,
      out_mu    => b_mu
    );

  u_horner : entity work.farrow_horner
    port map (
      clk       => clk,
      rst       => rst,
      in_valid  => b_valid,
      in_b      => b,
      in_mu     => b_mu,
      out_valid => out_valid,
      out_y     => out_y
    );

end architecture rtl;
