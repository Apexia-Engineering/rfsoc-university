-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- round_sat: drop SHIFT bits and reduce to OUT_W bits. RFSoC University, F4 module 1.
--
-- This starter does what a plain bit select does: it cuts the low bits off
-- (truncation) and lets a value that is too big wrap. Change it so that it
--   1. rounds to nearest, with an exact half going to the even neighbour,
--   2. clamps to the largest or smallest OUT_W-bit value when the result does not fit,
--   3. raises ovf in the same cycle as a clamped output.
-- Keep the latency at one clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity round_sat is
  generic (
    IN_W  : positive := 16;
    SHIFT : positive := 4;
    OUT_W : positive := 8
  );
  port (
    clk  : in    std_logic;
    din  : in    signed(IN_W - 1 downto 0);
    dout : out   signed(OUT_W - 1 downto 0);
    ovf  : out   std_logic -- this sample was clamped
  );
end entity round_sat;

architecture rtl of round_sat is

  signal q : signed(IN_W - 1 downto 0);

begin

  q <= shift_right(din, SHIFT); -- your rounding goes here

  process (clk)
  begin

    if rising_edge(clk) then
      dout <= q(OUT_W - 1 downto 0); -- your saturation goes here
      ovf  <= '0';
    end if;

  end process;

end architecture rtl;
