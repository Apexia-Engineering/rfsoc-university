-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- preadd_mac: y = (a + b) * c + d, one result per clock, latency 4.
-- RFSoC University, F4 module 9.
--
-- The four registers are where a DSP48E2 has them: inputs, pre-adder, multiplier, output adder.
-- a, b, c and d of one sample arrive on the same clock, and their result leaves on one clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity preadd_mac is
  port (
    clk       : in    std_logic;
    in_valid  : in    std_logic;
    a         : in    signed(17 downto 0);
    b         : in    signed(17 downto 0);
    c         : in    signed(17 downto 0);
    d         : in    signed(36 downto 0);
    out_valid : out   std_logic;
    y         : out   signed(37 downto 0)
  );
end entity preadd_mac;

architecture rtl of preadd_mac is

  signal a1, b1 : signed(17 downto 0);
  signal c1, c2 : signed(17 downto 0);
  signal d1, d2 : signed(36 downto 0);
  signal d3     : signed(36 downto 0);
  signal sum    : signed(18 downto 0);
  signal prod   : signed(36 downto 0);
  signal v      : std_logic_vector(3 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      v    <= v(2 downto 0) & in_valid;
      a1   <= a;                               -- clock 1
      b1   <= b;
      c1   <= c;
      d1   <= d;
      sum  <= resize(a1, 19) + resize(b1, 19); -- clock 2
      c2   <= c1;
      d2   <= d1;
      prod <= sum * c2;                        -- clock 3
      d3   <= d2;
      y    <= resize(prod, 38) + d3;           -- clock 4
    end if;

  end process;

  out_valid <= v(3);

end architecture rtl;
