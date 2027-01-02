-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_transposed: the delay line sits between the adders, so each clock period holds
-- one addition. The price is that one register drives every multiplier.
-- RFSoC University, F4 module 3. Latency 3.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_transposed is
  port (
    clk : in    std_logic;
    x   : in    signed(15 downto 0);
    y   : out   signed(OUT_W - 1 downto 0)
  );
end entity fir_transposed;

architecture rtl of fir_transposed is

  signal x1 : signed(15 downto 0);
  signal m  : prod_array(0 to N - 1);
  signal s  : sum_array(0 to N - 1);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      x1 <= x; -- fans out to all N multipliers

      for k in 0 to N - 1 loop

        m(k) <= resize(x1 * to_signed(H(k), 16), 33);
        if k = N - 1 then
          s(k) <= resize(m(k), OUT_W);
        else
          s(k) <= resize(m(k), OUT_W) + s(k + 1);
        end if;

      end loop;

    end if;

  end process;

  y <= s(0);

end architecture rtl;
