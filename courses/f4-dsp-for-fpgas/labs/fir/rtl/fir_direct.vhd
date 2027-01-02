-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_direct: the direct form, drawn the way textbooks draw it. A delay line holds
-- the last N samples, every tap multiplies at once, and one big adder sums the
-- products in a single clock. RFSoC University, F4 module 3. Latency 3.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_pkg.all;

entity fir_direct is
  port (
    clk : in    std_logic;
    x   : in    signed(15 downto 0);
    y   : out   signed(OUT_W - 1 downto 0)
  );
end entity fir_direct;

architecture rtl of fir_direct is

  signal d   : sample_array(0 to N - 1);
  signal m   : prod_array(0 to N - 1);
  signal sum : signed(OUT_W - 1 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then

      for k in 0 to N - 1 loop

        if k = 0 then
          d(k) <= x;
        else
          d(k) <= d(k - 1);
        end if;
        m(k) <= resize(d(k) * to_signed(H(k), 16), 33);

      end loop;

      y <= sum;
    end if;

  end process;

  -- N numbers added between two registers: this is the path that limits the clock.
  adder : process (all)

    variable acc : signed(OUT_W - 1 downto 0);

  begin

    acc := (others => '0');

    for k in 0 to N - 1 loop

      acc := acc + resize(m(k), OUT_W);

    end loop;

    sum <= acc;

  end process adder;

end architecture rtl;
