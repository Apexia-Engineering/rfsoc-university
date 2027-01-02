-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- FIR filter with complex samples and complex taps, and a second bank of taps to load in peace.
--
--   Load:    hold load = 1 with load_addr, load_re and load_im, one tap per clock. This fills the
--            standby bank; the filter keeps using the active one.
--   Switch:  commit = 1 for one clock copies the standby bank over the active bank, all taps at
--            once. Give every channel the same commit and they all change on the same sample.
--
-- Samples Q1.15, taps Q2.16 (CF fraction bits). The output is rounded half up and clamped.
-- Latency is 4 + log2(NT) clocks. NT must be a power of two.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;

entity cfir is
  generic (
    NT : positive := 16;
    DW : positive := 16;
    CW : positive := 18;
    CF : positive := 16
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    load      : in    std_logic;
    load_addr : in    unsigned(7 downto 0);
    load_re   : in    signed(CW - 1 downto 0);
    load_im   : in    signed(CW - 1 downto 0);
    commit    : in    std_logic;
    in_valid  : in    std_logic;
    in_re     : in    signed(DW - 1 downto 0);
    in_im     : in    signed(DW - 1 downto 0);
    out_valid : out   std_logic;
    out_re    : out   signed(DW - 1 downto 0);
    out_im    : out   signed(DW - 1 downto 0)
  );
end entity cfir;

architecture rtl of cfir is

  constant LEVELS : positive := integer(round(log2(real(2 * NT))));
  constant SW     : positive := DW + CW + LEVELS;

  type samples_t is array(0 to NT - 1) of signed(DW - 1 downto 0);

  type taps_t is array(0 to NT - 1) of signed(CW - 1 downto 0);

  type level_t is array(0 to 2 * NT - 1) of signed(SW - 1 downto 0);

  type tree_t is array(0 to LEVELS) of level_t;

  signal sb_re,  sb_im  : taps_t                                := (others => (others => '0'));
  signal act_re, act_im : taps_t                                := (others => (others => '0'));
  signal x_re,   x_im   : samples_t                             := (others => (others => '0'));
  signal t_re,   t_im   : tree_t                                := (others => (others => (others => '0')));
  signal valid          : std_logic_vector(LEVELS + 1 downto 0) := (others => '0');

  function round_clamp (
    s : signed(SW - 1 downto 0)
  ) return signed is

    variable half : signed(SW - 1 downto 0);
    variable r    : signed(SW - 1 downto 0);

  begin

    half         := (others => '0');
    half(CF - 1) := '1';
    r            := shift_right(s + half, CF);

    if r > 2 ** (DW - 1) - 1 then
      return to_signed(2 ** (DW - 1) - 1, DW);
    elsif r < -2 ** (DW - 1) then
      return to_signed(-2 ** (DW - 1), DW);
    else
      return resize(r, DW);
    end if;

  end function round_clamp;

begin

  taps : process (clk)
  begin

    if rising_edge(clk) then
      if load = '1' then
        sb_re(to_integer(load_addr)) <= load_re;
        sb_im(to_integer(load_addr)) <= load_im;
      end if;
      if commit = '1' then
        act_re <= sb_re;
        act_im <= sb_im;
      end if;
    end if;

  end process taps;

  filter : process (clk)
  begin

    if rising_edge(clk) then
      -- the last NT samples
      if in_valid = '1' then
        x_re <= in_re & x_re(0 to NT - 2);
        x_im <= in_im & x_im(0 to NT - 2);
      end if;

      -- four products per tap: (a + jb)(c + jd) = (ac - bd) + j(ad + bc)
      for k in 0 to NT - 1 loop

        t_re(0)(2 * k)     <= resize(x_re(k) * act_re(k), SW);
        t_re(0)(2 * k + 1) <= -resize(x_im(k) * act_im(k), SW);
        t_im(0)(2 * k)     <= resize(x_re(k) * act_im(k), SW);
        t_im(0)(2 * k + 1) <= resize(x_im(k) * act_re(k), SW);

      end loop;

      -- adder tree, one register per level
      for l in 1 to LEVELS loop

        for i in 0 to 2 * NT / 2 ** l - 1 loop

          t_re(l)(i) <= t_re(l - 1)(2 * i) + t_re(l - 1)(2 * i + 1);
          t_im(l)(i) <= t_im(l - 1)(2 * i) + t_im(l - 1)(2 * i + 1);

        end loop;

      end loop;

      out_re    <= round_clamp(t_re(LEVELS)(0));
      out_im    <= round_clamp(t_im(LEVELS)(0));
      valid     <= valid(LEVELS downto 0) & in_valid;
      out_valid <= valid(LEVELS + 1);

      if rst = '1' then
        valid     <= (others => '0');
        out_valid <= '0';
        x_re      <= (others => (others => '0'));
        x_im      <= (others => (others => '0'));
      end if;
    end if;

  end process filter;

end architecture rtl;
