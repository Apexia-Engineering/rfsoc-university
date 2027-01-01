-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_decim2: a 31-tap symmetric FIR that keeps every second output, with one multiplier. One rail.
-- RFSoC University, F4 module 11.
--
-- 16 different coefficients, and 16 clocks between outputs: the multiplier is busy every clock.
-- Latency is 21 clocks, from the second sample of a pair to the output it completes.
--
-- Hold rst high for at least 32 clocks: reset clears the sample memory one word at a time.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity fir_decim2 is
  generic (
    COEF_FILE : string := "../mem/fir_coefs.mem" -- path from tests/, where the simulator runs
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    x         : in    signed(17 downto 0); -- Q1.17
    out_valid : out   std_logic;
    y         : out   signed(15 downto 0)  -- Q1.15
  );
end entity fir_decim2;

architecture rtl of fir_decim2 is

  type coefs_t is array(0 to 15) of signed(17 downto 0);

  type ring_t is array(0 to 31) of signed(17 downto 0);

  impure function read_coefs return coefs_t is

    file     f    : text open read_mode is COEF_FILE;
    variable l    : line;
    variable word : std_logic_vector(19 downto 0);
    variable c    : coefs_t;

  begin

    for k in coefs_t'range loop

      readline(f, l);
      hread(l, word);
      c(k) := signed(word(17 downto 0));

    end loop;

    return c;

  end function read_coefs;

  constant HALF : signed(47 downto 0) := to_signed(2 ** 18, 48); -- half of the last bit kept: shift is 19
  constant HIGH : signed(47 downto 0) := to_signed(2 ** 15 - 1, 48);
  constant LOW  : signed(47 downto 0) := to_signed(-2 ** 15, 48);

  signal coef : coefs_t := read_coefs; -- taps 0 to 15; taps 16 to 30 are the same numbers

  -- The last 32 samples. New ones arrive while the filter still works on old ones, so they go to
  -- a ring: writing never moves a sample that is waiting to be read.
  signal ring         : ring_t               := (others => (others => '0'));
  signal wr           : unsigned(4 downto 0) := (others => '0');
  signal newest       : unsigned(4 downto 0) := (others => '0');
  signal second, busy : std_logic;
  signal n            : unsigned(3 downto 0) := (others => '1'); -- which coefficient

  signal early,  late : signed(17 downto 0);
  signal c1,     c2   : signed(17 downto 0);
  signal pair         : signed(18 downto 0);
  signal prod         : signed(36 downto 0);
  signal acc          : signed(47 downto 0) := (others => '0');
  signal v            : std_logic_vector(0 to 3); -- valid and "first product" travel with the data
  signal first        : std_logic_vector(1 to 3);

begin

  process (clk)

    variable shifted : signed(47 downto 0);

  begin

    if rising_edge(clk) then
      if rst = '1' or in_valid = '1' then
        ring(to_integer(wr)) <= x when rst = '0' else (others => '0');
        wr                   <= wr + 1;
      end if;
      -- control: start after the second sample of each pair
      if in_valid = '1' then
        second <= not second;
      end if;
      if in_valid = '1' and second = '1' then
        newest <= wr;
        n      <= (others => '0');
        busy   <= '1';
      elsif n = 15 then
        busy <= '0';
      else
        n <= n + 1;
      end if;
      -- clock 1: tap n and its mirror, tap 30 - n. Tap 15 is the middle and has no mirror.
      early <= ring(to_integer(newest - n));
      late  <= (others => '0') when n = 15 else ring(to_integer(newest - 30 + n));
      c1    <= coef(to_integer(n));
      -- clock 2: pre-adder
      pair <= resize(early, 19) + resize(late, 19);
      c2   <= c1;
      -- clock 3: product
      prod <= pair * c2;
      -- clock 4: accumulate. The first product starts a new sum, with the rounding half in it.
      if first(3) = '1' then
        acc <= HALF + prod;
      else
        acc <= acc + prod;
      end if;
      first <= (busy and (n ?= 0)) & first(1 to 2);
      v     <= (busy and (n ?= 15)) & v(0 to 2);
      -- clock 5: drop 19 bits, saturate to 16
      shifted   := shift_right(acc, 19);
      out_valid <= v(3);
      if shifted > HIGH then
        y <= HIGH(15 downto 0);
      elsif shifted < LOW then
        y <= LOW(15 downto 0);
      else
        y <= shifted(15 downto 0);
      end if;

      if rst = '1' then
        second    <= '0';
        busy      <= '0';
        n         <= (others => '1');
        v         <= (others => '0');
        out_valid <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
