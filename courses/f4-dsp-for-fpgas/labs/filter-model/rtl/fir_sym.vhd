-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_sym: a 65-tap symmetric FIR in transposed form, one sample per clock, latency 4.
-- RFSoC University, F4 module 8. This file is given; the model is the exercise.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity fir_sym is
  generic (
    TAPS      : positive := 65;
    SHIFT     : positive := 18;
    COEF_FILE : string   := "../vectors/coefs.mem" -- path from tests/, where the simulator runs
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    x         : in    signed(15 downto 0); -- Q1.15
    out_valid : out   std_logic;
    y         : out   signed(15 downto 0)  -- Q1.15
  );
end entity fir_sym;

architecture rtl of fir_sym is

  constant HALF_TAPS : positive := TAPS / 2 + 1;
  -- The sum of |h| is under 2^19 in the coefficient's integers, so 16 + 19 bits hold any output.
  constant S_W  : positive                 := 36;
  constant HALF : signed(S_W - 1 downto 0) := to_signed(2 ** (SHIFT - 1), S_W);

  type coefs_t is array(0 to HALF_TAPS - 1) of signed(17 downto 0);

  type prods_t is array(0 to HALF_TAPS - 1) of signed(33 downto 0);

  type sums_t is array(0 to TAPS) of signed(S_W - 1 downto 0);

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

  signal coef : coefs_t := read_coefs;
  signal x_r  : signed(15 downto 0);
  signal prod : prods_t;                                -- each product feeds two taps
  signal sum  : sums_t  := (others => (others => '0')); -- sum(TAPS) stays 0
  signal v    : std_logic_vector(0 to 2);

begin

  process (clk)

    variable rounded : signed(S_W - 1 downto 0);

  begin

    if rising_edge(clk) then
      v <= in_valid & v(0 to 1);
      -- clock 1
      if in_valid = '1' then
        x_r <= x;
      end if;
      -- clock 2
      if v(0) = '1' then

        for k in 0 to HALF_TAPS - 1 loop

          prod(k) <= x_r * coef(k);

        end loop;

      end if;
      -- clock 3
      if v(1) = '1' then

        for k in 0 to TAPS - 1 loop

          sum(k) <= sum(k + 1) + prod(minimum(k, TAPS - 1 - k));

        end loop;

      end if;
      -- clock 4
      rounded   := shift_right(sum(0) + HALF, SHIFT);
      out_valid <= v(2);
      if rounded > 32767 then
        y <= to_signed(32767, 16);
      elsif rounded < -32768 then
        y <= to_signed(-32768, 16);
      else
        y <= rounded(15 downto 0);
      end if;

      if rst = '1' then
        v         <= (others => '0');
        out_valid <= '0';
        sum       <= (others => (others => '0'));
      end if;
    end if;

  end process;

end architecture rtl;
