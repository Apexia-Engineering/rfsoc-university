-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sdf_stage: one stage of a single-path delay feedback FFT (radix-2, decimation in
-- frequency). In the first half of a block it fills its delay line and sends out the
-- differences left from the block before; in the second half it pairs each sample
-- with the one D clocks older. RFSoC University, F4 module 6 (reference answer).

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fft_pkg.all;

entity sdf_stage is
  generic (
    D_LOG2 : natural := 3 -- delay line of D = 2**D_LOG2 samples
  );
  port (
    clk     : in    std_logic;
    start_i : in    std_logic; -- high with the first sample of a frame
    re_i    : in    signed(15 downto 0);
    im_i    : in    signed(15 downto 0);
    start_o : out   std_logic; -- start_i, D + 3 clocks later
    re_o    : out   signed(15 downto 0);
    im_o    : out   signed(15 downto 0)
  );
end entity sdf_stage;

architecture rtl of sdf_stage is

  constant D : positive := 2 ** D_LOG2;

  type sample_array is array(natural range <>) of signed(15 downto 0);

  -- v / 2, an exact half to the even neighbour, and clamped: (max - min) / 2 rounds
  -- up to one more than 16 bits can hold.

  function halve (
    v : signed(16 downto 0)
  ) return signed is

    variable h : signed(16 downto 0);

  begin

    h := shift_right(v, 1);

    if v(1 downto 0) = "11" then
      h := h + 1; -- odd, and the even neighbour is above
    end if;

    if h > 32767 then
      h := to_signed(32767, 17);
    end if;

    return h(15 downto 0);

  end function halve;

  -- A product with 16 fraction bits back to 16 bits: round to even, then clamp.

  function narrow (
    v : signed(34 downto 0)
  ) return signed is

    variable s : signed(35 downto 0);
    variable q : signed(19 downto 0);

  begin

    s := resize(v, 36) + 32768;
    q := s(35 downto 16);

    if unsigned(v(15 downto 0)) = 32768 then
      q(0) := '0';
    end if;

    if q > 32767 then
      q := to_signed(32767, 20);
    elsif q < -32768 then
      q := to_signed(-32768, 20);
    end if;

    return q(15 downto 0);

  end function narrow;

  signal cnt              : unsigned(D_LOG2 downto 0)        := (others => '0'); -- where the sample is in a block of 2D
  signal pos              : unsigned(D_LOG2 downto 0);
  signal second           : std_logic;                                           -- the second half of the block
  signal dl_re,   dl_im   : sample_array(0 to D - 1);                            -- the delay line
  signal old_re,  old_im  : signed(15 downto 0);                                 -- what it gives back, D clocks later
  signal push_re, push_im : signed(15 downto 0);                                 -- what goes into it
  signal out_re,  out_im  : signed(15 downto 0);                                 -- what goes to the twiddle multiplier
  signal u_re,    u_im    : signed(15 downto 0);
  signal w_re,    w_im    : signed(17 downto 0);
  signal p_rr             : signed(33 downto 0);
  signal p_ii             : signed(33 downto 0);
  signal p_ri             : signed(33 downto 0);
  signal p_ir             : signed(33 downto 0);
  signal start_q          : std_logic_vector(D + 2 downto 0) := (others => '0');

begin

  pos    <= (others => '0') when start_i = '1' else
            cnt;
  second <= pos(D_LOG2);
  old_re <= dl_re(D - 1);
  old_im <= dl_im(D - 1);

  butterfly : process (all)
  begin

    if second = '0' then
      push_re <= re_i;
      push_im <= im_i;
      out_re  <= old_re; -- (a - b) / 2 from the previous block
      out_im  <= old_im;
    else
      push_re <= halve(resize(old_re, 17) - resize(re_i, 17));
      push_im <= halve(resize(old_im, 17) - resize(im_i, 17));
      out_re  <= halve(resize(old_re, 17) + resize(re_i, 17));
      out_im  <= halve(resize(old_im, 17) + resize(im_i, 17));
    end if;

  end process butterfly;

  process (clk)

    variable k : natural range 0 to TW_N - 1;

  begin

    if rising_edge(clk) then
      cnt     <= pos + 1;
      start_q <= start_q(D + 1 downto 0) & start_i;
      -- Shift the delay line by one sample.
      for i in 0 to D - 1 loop

        if i = 0 then
          dl_re(i) <= push_re;
          dl_im(i) <= push_im;
        else
          dl_re(i) <= dl_re(i - 1);
          dl_im(i) <= dl_im(i - 1);
        end if;

      end loop;

      -- The twiddle exp(-2j*pi*k/(2D)) goes with the differences; the sums get exactly 1.
      if second = '1' then
        k := 0;
      else
        k := to_integer(pos) * (TW_N / D);
      end if;
      u_re <= out_re;
      u_im <= out_im;
      w_re <= to_signed(TW_RE(k), 18);
      w_im <= to_signed(TW_IM(k), 18);

      p_rr <= u_re * w_re;
      p_ii <= u_im * w_im;
      p_ri <= u_re * w_im;
      p_ir <= u_im * w_re;

      re_o <= narrow(resize(p_rr, 35) - resize(p_ii, 35));
      im_o <= narrow(resize(p_ri, 35) + resize(p_ir, 35));
    end if;

  end process;

  start_o <= start_q(D + 2);

end architecture rtl;
