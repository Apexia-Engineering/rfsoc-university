-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- pfir_decim: a 64-tap FIR that only computes the outputs it keeps. Each of the K
-- multipliers serves M taps, one per clock, and an accumulator adds up the M turns.
-- RFSoC University, F4 module 4.
--
-- One line is wrong. An output ends with the newest sample of its block, and the
-- newest sample belongs with H(0). Work out which coefficient the sample that
-- arrives first (t = 0) needs, and fix phase. The DC test passes already: find out
-- why it cannot see this bug.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.pfir_pkg.all;

entity pfir_decim is
  generic (
    M : positive := 4 -- decimation, a power of two
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;
    x       : in    signed(15 downto 0); -- one sample every clock
    y       : out   signed(OUT_W - 1 downto 0);
    y_valid : out   std_logic            -- one clock in every M
  );
end entity pfir_decim;

architecture rtl of pfir_decim is

  constant K : positive := TAPS / M; -- multipliers

  type sample_array is array(natural range <>) of signed(15 downto 0);

  type prod_array is array(natural range <>) of signed(31 downto 0);

  signal t     : natural range 0 to M - 1;       -- which sample of the block x is
  signal phase : natural range 0 to M - 1;       -- which coefficient of each group it needs
  signal line  : sample_array(0 to (K - 1) * M); -- line(j*M) is x, j*M clocks later
  signal c     : sample_array(0 to K - 1);
  signal p     : prod_array(0 to K - 1);
  signal sum   : signed(OUT_W - 1 downto 0);
  signal s     : signed(OUT_W - 1 downto 0);
  signal acc   : signed(OUT_W - 1 downto 0);
  signal first : std_logic_vector(2 downto 0);   -- block markers, delayed with the data
  signal last  : std_logic_vector(2 downto 0);

begin

  phase <= t; -- your line

  adder : process (all)

    variable v : signed(OUT_W - 1 downto 0);

  begin

    v := (others => '0');

    for j in 0 to K - 1 loop

      v := v + resize(p(j), OUT_W);

    end loop;

    sum <= v;

  end process adder;

  process (clk)
  begin

    if rising_edge(clk) then
      line <= x & line(0 to (K - 1) * M - 1);

      for j in 0 to K - 1 loop

        c(j) <= to_signed(H(j * M + phase), 16); -- a small ROM per multiplier
        p(j) <= line(j * M) * c(j);

      end loop;

      s <= sum;
      if first(2) = '1' then
        acc <= s;
      else
        acc <= acc + s;                          -- M sums make one output
      end if;
      if rst = '1' then
        t       <= 0;
        first   <= (others => '0');
        last    <= (others => '0');
        y_valid <= '0';
      else
        t       <= (t + 1) mod M;
        first   <= first(1 downto 0) & '0';
        last    <= last(1 downto 0) & '0';
        y_valid <= last(2);
        if t = 0 then
          first(0) <= '1';
        end if;
        if t = M - 1 then
          last(0) <= '1';
        end if;
      end if;
    end if;

  end process;

  y <= acc;

end architecture rtl;
