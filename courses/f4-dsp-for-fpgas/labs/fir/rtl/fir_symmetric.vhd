-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_symmetric: a systolic FIR that uses H(k) = H(N-1-k). The pre-adder sums the two
-- samples that share a coefficient, so N taps need N/2 multipliers.
-- RFSoC University, F4 module 3.
--
-- The structure is complete, but two numbers in it are wrong:
--   1. MIRROR, the length of the delay line that feeds the D ports. Work out how old
--      the sample in a2(k) is, how much older its partner must be, and count the
--      registers the partner passes through after the delay line.
--   2. The width of the pre-adder's result.
-- The tests tell you which one you are looking at. Latency N/2 + 4.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_symmetric is
  port (
    clk : in    std_logic;
    x   : in    signed(15 downto 0);
    y   : out   signed(OUT_W - 1 downto 0)
  );
end entity fir_symmetric;

architecture rtl of fir_symmetric is

  constant M      : positive := N / 2; -- multipliers
  constant MIRROR : positive := N / 2; -- your number

  signal line : sample_array(0 to MIRROR - 1); -- delays x for the other half of the taps
  signal a1   : sample_array(0 to M - 1);
  signal a2   : sample_array(0 to M - 1);
  signal d1   : sample_array(0 to M - 1);
  signal ad   : sample_array(0 to M - 1);
  signal p    : prod_array(0 to M - 1);
  signal s    : sum_array(0 to M - 1);

begin

  process (clk)
  begin

    if rising_edge(clk) then

      for k in 0 to MIRROR - 1 loop

        if k = 0 then
          line(k) <= x;
        else
          line(k) <= line(k - 1);
        end if;

      end loop;

      for k in 0 to M - 1 loop

        if k = 0 then
          a1(k) <= x;
          s(k)  <= resize(p(k), OUT_W);
        else
          a1(k) <= a2(k - 1);                             -- AREG = 2, and the A cascade
          s(k)  <= resize(p(k), OUT_W) + s(k - 1);
        end if;
        a2(k) <= a1(k);
        d1(k) <= line(MIRROR - 1);                        -- DREG: the same sample goes to every slice
        ad(k) <= a2(k) + d1(k);
        p(k)  <= resize(ad(k) * to_signed(H(k), 16), 33);

      end loop;

    end if;

  end process;

  y <= s(M - 1);

end architecture rtl;
