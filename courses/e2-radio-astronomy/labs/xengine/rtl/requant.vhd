-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Scale a wide complex sample and round it to a few bits.
--
--   coef      unsigned gain. The output is re * coef / 2**SHIFT, rounded to the nearest integer.
--   q_re/im   W bits, from -(2**(W-1) - 1) to +(2**(W-1) - 1). The most negative code is never used:
--             the range is then the same on both sides, and clipped noise has no offset.
--   clip      1 when either part was too large. Count these: they tell you whether the level is right.
--
-- Two clocks from in_valid to out_valid. chan0 travels with its sample.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity requant is
  generic (
    IN_W   : positive := 18;
    COEF_W : positive := 16;
    SHIFT  : positive := 16;
    W      : positive := 4
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    coef      : in    unsigned(COEF_W - 1 downto 0);
    in_valid  : in    std_logic;
    in_chan0  : in    std_logic;
    in_re     : in    signed(IN_W - 1 downto 0);
    in_im     : in    signed(IN_W - 1 downto 0);
    out_valid : out   std_logic;
    out_chan0 : out   std_logic;
    q_re      : out   signed(W - 1 downto 0);
    q_im      : out   signed(W - 1 downto 0);
    clip      : out   std_logic
  );
end entity requant;

architecture rtl of requant is

  constant PW   : positive                := IN_W + COEF_W + 1;
  constant HALF : signed(PW - 1 downto 0) := shift_left(to_signed(1, PW), SHIFT - 1);
  constant TOP  : integer                 := 2 ** (W - 1) - 1;

  signal p_re : signed(PW - 1 downto 0);
  signal p_im : signed(PW - 1 downto 0);
  signal r_re : signed(PW - 1 downto 0);
  signal r_im : signed(PW - 1 downto 0);
  signal v1   : std_logic := '0';
  signal c1   : std_logic := '0';

  function limit (
    x : signed
  ) return signed is
  begin

    -- TASK 2: this keeps the low bits, so a value that is too large wraps to the other sign.
    -- Return +TOP or -TOP instead when x is outside that range.
    return x(W - 1 downto 0);

  end function limit;

  function outside (
    x : signed
  ) return std_logic is
  begin

    if x > TOP or x < -TOP then
      return '1';
    end if;

    return '0';

  end function outside;

begin

  -- TASK 1: this rounds down, always. Round to the nearest: add HALF before the shift.
  r_re <= shift_right(p_re, SHIFT);
  r_im <= shift_right(p_im, SHIFT);

  main : process (clk)
  begin

    if rising_edge(clk) then
      p_re      <= in_re * signed('0' & coef);
      p_im      <= in_im * signed('0' & coef);
      v1        <= in_valid;
      c1        <= in_chan0;
      q_re      <= limit(r_re);
      q_im      <= limit(r_im);
      clip      <= v1 and (outside(r_re) or outside(r_im));
      out_valid <= v1;
      out_chan0 <= c1;

      if rst = '1' then
        v1        <= '0';
        out_valid <= '0';
        clip      <= '0';
      end if;
    end if;

  end process main;

end architecture rtl;
