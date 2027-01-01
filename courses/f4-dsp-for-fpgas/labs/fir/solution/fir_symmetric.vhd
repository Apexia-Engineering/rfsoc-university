-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_symmetric: a systolic FIR that uses H(k) = H(N-1-k). The pre-adder sums the two
-- samples that share a coefficient, so N taps need N/2 multipliers.
-- RFSoC University, F4 module 3 (reference answer). Latency N/2 + 4.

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

  constant M : positive := N / 2; -- multipliers
  -- Tap k needs the sample N-1-2k clocks older than the one in a2(k). That one is
  -- already 2k+2 clocks old, so the other is N+1 clocks old for every k: N registers
  -- here and one in d1.
  constant MIRROR : positive := N;

  signal line : sample_array(0 to MIRROR - 1); -- delays x for the other half of the taps
  signal a1   : sample_array(0 to M - 1);
  signal a2   : sample_array(0 to M - 1);
  signal d1   : sample_array(0 to M - 1);
  signal ad   : pre_array(0 to M - 1);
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
        ad(k) <= resize(a2(k), 17) + resize(d1(k), 17);
        p(k)  <= resize(ad(k) * to_signed(H(k), 16), 33);

      end loop;

    end if;

  end process;

  y <= s(M - 1);

end architecture rtl;
