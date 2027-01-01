-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Cross-multiply two inputs channel by channel, and accumulate acc_len spectra.
--
-- The channels of one spectrum arrive in order, one per valid clock. in_chan0 marks channel 0.
-- For each channel the block adds up
--   aa = |a|^2        bb = |b|^2        ab = a x conj(b)
-- and presents the sums once, during the last spectrum of the accumulation. A new accumulation starts
-- with the next spectrum, so no data is lost. Needs 3 channels or more, so that a channel's sum is
-- back in the memory before the same channel comes round again.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;

entity xeng is
  generic (
    W     : positive := 4;
    NCH   : positive := 16;
    ACC_W : positive := 32
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    acc_len   : in    unsigned(15 downto 0); -- spectra in one accumulation, 1 or more
    in_valid  : in    std_logic;
    in_chan0  : in    std_logic;
    a_re      : in    signed(W - 1 downto 0);
    a_im      : in    signed(W - 1 downto 0);
    b_re      : in    signed(W - 1 downto 0);
    b_im      : in    signed(W - 1 downto 0);
    out_valid : out   std_logic;
    out_chan  : out   unsigned(integer(ceil(log2(real(NCH)))) - 1 downto 0);
    aa        : out   signed(ACC_W - 1 downto 0);
    bb        : out   signed(ACC_W - 1 downto 0);
    ab_re     : out   signed(ACC_W - 1 downto 0);
    ab_im     : out   signed(ACC_W - 1 downto 0)
  );
end entity xeng;

architecture rtl of xeng is

  constant PW : positive := 2 * W + 1;

  subtype sum_t is signed(ACC_W - 1 downto 0);

  type sums_t is record
    aa : sum_t;
    bb : sum_t;
    re : sum_t;
    im : sum_t;
  end record sums_t;

  type mem_t is array(0 to NCH - 1) of sums_t;

  signal mem : mem_t := (others => (others => (others => '0')));

  -- Which channel is this, and which spectrum of the accumulation?
  signal chan    : integer range 0 to NCH - 1 := 0;
  signal chan_q  : integer range 0 to NCH - 1 := 0;
  signal spec    : unsigned(15 downto 0)      := (others => '0');
  signal running : std_logic                  := '0';
  signal go      : std_logic;
  signal first   : std_logic;
  signal last    : std_logic;

  -- One clock later: the products, and the old sums from memory.
  signal p_aa   : signed(PW - 1 downto 0);
  signal p_bb   : signed(PW - 1 downto 0);
  signal p_re   : signed(PW - 1 downto 0);
  signal p_im   : signed(PW - 1 downto 0);
  signal old    : sums_t;
  signal chan1  : integer range 0 to NCH - 1 := 0;
  signal v1     : std_logic                  := '0';
  signal first1 : std_logic                  := '0';
  signal last1  : std_logic                  := '0';

begin

  go    <= in_valid and (running or in_chan0);
  chan  <= 0 when in_chan0 = '1' else
           chan_q;
  first <= '1' when spec = 0 else
           '0';
  last  <= '1' when spec = acc_len - 1 else
           '0';

  count : process (clk)
  begin

    if rising_edge(clk) then
      if go = '1' then
        running <= '1';
        if chan = NCH - 1 then
          chan_q <= 0;
          if last = '1' then
            spec <= (others => '0');
          else
            spec <= spec + 1;
          end if;
        else
          chan_q <= chan + 1;
        end if;
      end if;

      if rst = '1' then
        running <= '0';
        spec    <= (others => '0');
        chan_q  <= 0;
      end if;
    end if;

  end process count;

  multiply : process (clk)
  begin

    if rising_edge(clk) then
      p_aa <= resize(a_re * a_re, PW) + resize(a_im * a_im, PW);
      p_bb <= resize(b_re * b_re, PW) + resize(b_im * b_im, PW);
      -- TASK 3: this is a x b. Make it a x conj(b).
      p_re   <= resize(a_re * b_re, PW) - resize(a_im * b_im, PW);
      p_im   <= resize(a_im * b_re, PW) + resize(a_re * b_im, PW);
      old    <= mem(chan);
      chan1  <= chan;
      first1 <= first;
      last1  <= last;
      v1     <= go and not rst;
    end if;

  end process multiply;

  accumulate : process (clk)

    variable sum : sums_t;

  begin

    if rising_edge(clk) then
      -- TASK 4: this adds to the old sums for ever. The first spectrum of an accumulation
      -- (first1 = '1') must start from zero.
      sum    := old;
      sum.aa := sum.aa + resize(p_aa, ACC_W);
      sum.bb := sum.bb + resize(p_bb, ACC_W);
      sum.re := sum.re + resize(p_re, ACC_W);
      sum.im := sum.im + resize(p_im, ACC_W);
      if v1 = '1' then
        mem(chan1) <= sum;
      end if;

      out_valid <= v1 and last1 and not rst;
      out_chan  <= to_unsigned(chan1, out_chan'length);
      aa        <= sum.aa;
      bb        <= sum.bb;
      ab_re     <= sum.re;
      ab_im     <= sum.im;
    end if;

  end process accumulate;

end architecture rtl;
