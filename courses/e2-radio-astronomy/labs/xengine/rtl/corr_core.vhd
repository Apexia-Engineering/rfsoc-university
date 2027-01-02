-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Two inputs from two F-engines: requantize each to W bits, then cross-multiply and accumulate.
-- Both inputs must carry the same channel on the same clock. clips counts samples that were too large.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;

entity corr_core is
  generic (
    IN_W   : positive := 18;
    COEF_W : positive := 16;
    SHIFT  : positive := 16;
    W      : positive := 4;
    NCH    : positive := 16;
    ACC_W  : positive := 32
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    acc_len   : in    unsigned(15 downto 0);
    coef_a    : in    unsigned(COEF_W - 1 downto 0);
    coef_b    : in    unsigned(COEF_W - 1 downto 0);
    in_valid  : in    std_logic;
    in_chan0  : in    std_logic;
    a_re      : in    signed(IN_W - 1 downto 0);
    a_im      : in    signed(IN_W - 1 downto 0);
    b_re      : in    signed(IN_W - 1 downto 0);
    b_im      : in    signed(IN_W - 1 downto 0);
    out_valid : out   std_logic;
    out_chan  : out   unsigned(integer(ceil(log2(real(NCH)))) - 1 downto 0);
    aa        : out   signed(ACC_W - 1 downto 0);
    bb        : out   signed(ACC_W - 1 downto 0);
    ab_re     : out   signed(ACC_W - 1 downto 0);
    ab_im     : out   signed(ACC_W - 1 downto 0);
    clips_a   : out   unsigned(31 downto 0);
    clips_b   : out   unsigned(31 downto 0)
  );
end entity corr_core;

architecture rtl of corr_core is

  signal v      : std_logic;
  signal c0     : std_logic;
  signal clip_a : std_logic;
  signal clip_b : std_logic;
  signal qa_re  : signed(W - 1 downto 0);
  signal qa_im  : signed(W - 1 downto 0);
  signal qb_re  : signed(W - 1 downto 0);
  signal qb_im  : signed(W - 1 downto 0);

begin

  qa : entity work.requant
    generic map (
      IN_W   => IN_W,
      COEF_W => COEF_W,
      SHIFT  => SHIFT,
      W      => W
    )
    port map (
      clk       => clk,
      rst       => rst,
      coef      => coef_a,
      in_valid  => in_valid,
      in_chan0  => in_chan0,
      in_re     => a_re,
      in_im     => a_im,
      out_valid => v,
      out_chan0 => c0,
      q_re      => qa_re,
      q_im      => qa_im,
      clip      => clip_a
    );

  qb : entity work.requant
    generic map (
      IN_W   => IN_W,
      COEF_W => COEF_W,
      SHIFT  => SHIFT,
      W      => W
    )
    port map (
      clk       => clk,
      rst       => rst,
      coef      => coef_b,
      in_valid  => in_valid,
      in_chan0  => in_chan0,
      in_re     => b_re,
      in_im     => b_im,
      out_valid => open,
      out_chan0 => open,
      q_re      => qb_re,
      q_im      => qb_im,
      clip      => clip_b
    );

  x : entity work.xeng
    generic map (
      W     => W,
      NCH   => NCH,
      ACC_W => ACC_W
    )
    port map (
      clk       => clk,
      rst       => rst,
      acc_len   => acc_len,
      in_valid  => v,
      in_chan0  => c0,
      a_re      => qa_re,
      a_im      => qa_im,
      b_re      => qb_re,
      b_im      => qb_im,
      out_valid => out_valid,
      out_chan  => out_chan,
      aa        => aa,
      bb        => bb,
      ab_re     => ab_re,
      ab_im     => ab_im
    );

  count : process (clk)
  begin

    if rising_edge(clk) then
      if clip_a = '1' then
        clips_a <= clips_a + 1;
      end if;
      if clip_b = '1' then
        clips_b <= clips_b + 1;
      end if;

      if rst = '1' then
        clips_a <= (others => '0');
        clips_b <= (others => '0');
      end if;
    end if;

  end process count;

end architecture rtl;
