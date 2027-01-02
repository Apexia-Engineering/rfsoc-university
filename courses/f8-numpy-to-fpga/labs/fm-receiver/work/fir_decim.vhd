-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_decim: a low-pass filter that keeps one output in R, with one multiplier.
-- Only the outputs that are kept are computed, so N multiplies are spread over R
-- input samples. golden.fir_decim() is the model.
-- RFSoC University, F8 module 9.
--
-- Your turn. The sample memory, the counters and the control flags are done. The
-- three steps of the datapath are not:
--   1. Read the sample that tap k multiplies. Samples the filter has not received
--      yet count as zero: `have` says how many it may use.
--   2. Accumulate. first(1) is high with the first product, v(1) with every one.
--      Starting the sum at HALF does the rounding for free.
--   3. Shift and clamp.
-- golden.fir_decim() says what comes out, and
-- `make test BLOCK=fir HDL=vhdl` checks it.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.hex_pkg.all;

entity fir_decim is
  generic (
    N         : integer := 128; -- taps, a power of two
    R         : integer := 8;   -- keep one output in R
    SHIFT     : integer := 18;  -- fractional bits in the taps
    TAPS_FILE : string  := "tables/chan.hex"
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    s_valid : in    std_logic;
    s_data  : in    signed(15 downto 0);
    m_valid : out   std_logic;
    m_data  : out   signed(15 downto 0);
    overrun : out   std_logic -- sticky: a new output was due before the last one was done
  );
end entity fir_decim;

architecture rtl of fir_decim is

  constant ACC_BITS : integer                  := 40;
  constant HALF     : integer                  := 2 ** (SHIFT - 1);
  constant TAPS     : word_array_t(0 to N - 1) := read_hex(TAPS_FILE, N);

  -- The sample memory is twice as long as the filter. New samples keep arriving
  -- while an output is being computed, and must not land on ones still to be read.
  signal mem    : word_array_t(0 to 2 * N - 1);
  signal wr     : integer range 0 to 2 * N - 1; -- where the next sample goes
  signal start  : integer range 0 to 2 * N - 1; -- the newest sample of the output being computed
  signal k      : integer range 0 to N - 1;     -- which tap
  signal filled : integer range 0 to N;         -- samples since reset, stops at N
  signal have   : integer range 0 to N;         -- how many of them this output may use
  signal skip   : integer range 0 to R - 1;
  signal busy   : std_logic;
  signal due    : std_logic;
  signal at_0   : std_logic;                    -- reading the first tap
  signal at_end : std_logic;                    -- reading the last

  signal x_q     : signed(15 downto 0);
  signal h_q     : signed(15 downto 0);
  signal p_q     : signed(31 downto 0);
  signal acc     : signed(ACC_BITS - 1 downto 0);
  signal rounded : signed(ACC_BITS - 1 downto 0);
  signal v       : std_logic_vector(1 downto 0); -- flags that travel with the data
  signal first   : std_logic_vector(1 downto 0);
  signal last    : std_logic_vector(2 downto 0);

begin

  due    <= '1' when s_valid = '1' and skip = R - 1 else
            '0';
  at_0   <= '1' when busy = '1' and k = 0 else
            '0';
  at_end <= '1' when busy = '1' and k = N - 1 else
            '0';

  datapath : process (clk)
  begin

    if rising_edge(clk) then
      if s_valid = '1' then
        mem(wr) <= s_data;
      end if;

      -- Read a sample and its tap, multiply, accumulate.
      x_q <= mem(start);                     -- TODO 1: always the newest sample
      h_q <= TAPS(k);
      p_q <= x_q * h_q;
      acc <= resize(p_q, ACC_BITS) + HALF;   -- TODO 2: keeps only the last product

      m_data <= rounded(15 downto 0);        -- TODO 3: wraps when the sum is too large
    end if;

  end process datapath;

  rounded <= shift_right(acc, SHIFT);

  control : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        wr      <= 0;
        start   <= 0;
        k       <= 0;
        filled  <= 0;
        have    <= 0;
        skip    <= 0;
        busy    <= '0';
        v       <= (others => '0');
        first   <= (others => '0');
        last    <= (others => '0');
        m_valid <= '0';
        overrun <= '0';
      else
        if s_valid = '1' then
          wr   <= (wr + 1) mod (2 * N);
          skip <= (skip + 1) mod R;
          if filled < N then
            filled <= filled + 1;
          end if;
        end if;
        if due = '1' then
          start <= wr;
          have  <= minimum(filled + 1, N);
          k     <= 0;
          busy  <= '1';
          if busy = '1' and k < N - 1 then
            overrun <= '1';
          end if;
        elsif busy = '1' then
          if k = N - 1 then
            busy <= '0';
          else
            k <= k + 1;
          end if;
        end if;
        v       <= v(0) & busy;
        first   <= first(0) & at_0;
        last    <= last(1 downto 0) & at_end;
        m_valid <= last(2);
      end if;
    end if;

  end process control;

end architecture rtl;
