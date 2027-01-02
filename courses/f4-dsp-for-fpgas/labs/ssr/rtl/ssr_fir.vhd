-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ssr_fir: a 16-tap FIR that takes L samples and gives L samples every clock. Latency 5.
-- RFSoC University, F4 module 10.
--
-- Lane k of a word holds sample n L + k. Lane 0 is the oldest and sits in the lowest bits.
-- 16 L multipliers: every output needs its own 16 products, and there are L outputs per clock.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity ssr_fir is
  generic (
    L         : positive := 8;
    COEF_FILE : string   := "../coefs.mem" -- path from tests/, where the simulator runs
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic;
    in_valid  : in    std_logic;
    x         : in    std_logic_vector(L * 16 - 1 downto 0); -- L samples, Q1.15
    out_valid : out   std_logic;
    y         : out   std_logic_vector(L * 16 - 1 downto 0)
  );
end entity ssr_fir;

architecture rtl of ssr_fir is

  constant TAPS  : positive            := 16;
  constant SHIFT : positive            := 15; -- coefficients are Q1.15
  constant HALF  : signed(35 downto 0) := to_signed(2 ** (SHIFT - 1), 36);

  type samples_t is array(natural range <>) of signed(15 downto 0);

  type prods_t is array(0 to L - 1, 0 to TAPS - 1) of signed(31 downto 0);

  type parts_t is array(0 to L - 1, 0 to 3) of signed(33 downto 0);

  type sums_t is array(0 to L - 1) of signed(35 downto 0);

  impure function read_coefs return samples_t is

    file     f      : text open read_mode is COEF_FILE;
    variable line_v : line;
    variable word   : std_logic_vector(15 downto 0);
    variable c      : samples_t(0 to TAPS - 1);

  begin

    for k in c'range loop

      readline(f, line_v);
      hread(line_v, word);
      c(k) := signed(word);

    end loop;

    return c;

  end function read_coefs;

  signal coef : samples_t(0 to TAPS - 1) := read_coefs;

  -- win(0) is the oldest sample any lane needs, win(TAPS - 1 + k) is lane k of the newest word.
  signal win  : samples_t(0 to TAPS + L - 2);
  signal prod : prods_t;
  signal part : parts_t;
  signal sum  : sums_t;
  signal v    : std_logic_vector(0 to 3);

begin

  process (clk)

    variable rounded : signed(35 downto 0);

  begin

    if rising_edge(clk) then
      v         <= in_valid & v(0 to 2);
      out_valid <= v(3);
      -- clock 1: slide by a whole word
      if in_valid = '1' then
        -- TODO: move win(0) to win(TAPS - 2) on by one word, then put the L new samples,
        -- lane 0 first, into win(TAPS - 1) and up.
        win <= (others => (others => '0'));
      end if;

      for k in 0 to L - 1 loop

        -- clock 2: output n L + k needs inputs n L + k - i
        for i in 0 to TAPS - 1 loop

          -- TODO: which entry of win is that?
          prod(k, i) <= coef(i) * win(0);

        end loop;

        -- clock 3: four sums of four
        for j in 0 to 3 loop

          part(k, j) <= resize(prod(k, 4 * j), 34) + prod(k, 4 * j + 1) + prod(k, 4 * j + 2) + prod(k, 4 * j + 3);

        end loop;

        -- clock 4
        sum(k) <= resize(part(k, 0), 36) + part(k, 1) + part(k, 2) + part(k, 3);
        -- clock 5
        rounded := shift_right(sum(k) + HALF, SHIFT);
        if rounded > 32767 then
          y(k * 16 + 15 downto k * 16) <= x"7FFF";
        elsif rounded < -32768 then
          y(k * 16 + 15 downto k * 16) <= x"8000";
        else
          y(k * 16 + 15 downto k * 16) <= std_logic_vector(rounded(15 downto 0));
        end if;

      end loop;

      if rst = '1' then
        v         <= (others => '0');
        out_valid <= '0';
        win       <= (others => (others => '0'));
      end if;
    end if;

  end process;

end architecture rtl;
