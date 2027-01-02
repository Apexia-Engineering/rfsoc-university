-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mixer: a real sample times (cosine - j sine), rounded from 32 fraction bits to 17. Latency 3.
-- RFSoC University, F4 module 11.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity mixer is
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    x         : in    signed(15 downto 0); -- Q1.15
    cosine    : in    signed(17 downto 0); -- Q1.17
    sine      : in    signed(17 downto 0);
    out_valid : out   std_logic;
    i         : out   signed(17 downto 0); -- Q1.17
    q         : out   signed(17 downto 0)
  );
end entity mixer;

architecture rtl of mixer is

  constant HALF : signed(34 downto 0) := to_signed(2 ** 14, 35); -- half of the new last bit

  signal x_r          : signed(15 downto 0);
  signal cos_r, sin_r : signed(17 downto 0);
  signal p_cos, p_sin : signed(33 downto 0);
  signal v            : std_logic_vector(2 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v     <= v(1 downto 0) & in_valid;
      x_r   <= x;                                         -- clock 1
      cos_r <= cosine;
      sin_r <= sine;
      p_cos <= x_r * cos_r;                               -- clock 2
      p_sin <= x_r * sin_r;
      -- TODO clock 3: the two rails. The mixer shifts down, so it multiplies by cosine - j sine.
      -- Add HALF once to each, then shift right by 15 and keep 18 bits.
      i <= (others => '0');
      q <= (others => '0');
      if rst = '1' then
        v <= (others => '0');
      end if;
    end if;

  end process;

  out_valid <= v(2);

end architecture rtl;
