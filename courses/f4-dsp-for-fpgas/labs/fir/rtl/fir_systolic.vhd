-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_systolic: data and partial sums both move one DSP slice at a time, so no net is
-- longer than the hop to the next slice. Each tap delays the data by two clocks and
-- the sum by one. RFSoC University, F4 module 3. Latency N + 3.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_systolic is
  port (
    clk : in    std_logic;
    x   : in    signed(15 downto 0);
    y   : out   signed(OUT_W - 1 downto 0)
  );
end entity fir_systolic;

architecture rtl of fir_systolic is

  signal a1 : sample_array(0 to N - 1);
  signal a2 : sample_array(0 to N - 1);
  signal m  : prod_array(0 to N - 1);
  signal s  : sum_array(0 to N - 1);

begin

  process (clk)
  begin

    if rising_edge(clk) then

      for k in 0 to N - 1 loop

        if k = 0 then
          a1(k) <= x;
          s(k)  <= resize(m(k), OUT_W);
        else
          a1(k) <= a2(k - 1);                             -- the A cascade, ACIN to ACOUT
          s(k)  <= resize(m(k), OUT_W) + s(k - 1);        -- the P cascade, PCIN to PCOUT
        end if;
        a2(k) <= a1(k);
        m(k)  <= resize(a2(k) * to_signed(H(k), 16), 33);

      end loop;

    end if;

  end process;

  y <= s(N - 1);

end architecture rtl;
