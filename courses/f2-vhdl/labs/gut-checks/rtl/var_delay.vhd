-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- var_delay: meant to be a 4-clock delay line in one process, with a variable.
-- F2 module 12, gut check. The loop runs the wrong way.

library ieee;
use ieee.std_logic_1164.all;

entity var_delay is
  port (
    clk  : in    std_logic;
    din  : in    std_logic;
    dout : out   std_logic
  );
end entity var_delay;

architecture rtl of var_delay is

begin

  process (clk)

    variable tap : std_logic_vector(0 to 4) := (others => '0');

  begin

    if rising_edge(clk) then
      tap(0) := din;

      for i in 1 to 4 loop

        tap(i) := tap(i - 1);

      end loop;

      dout <= tap(4);
    end if;

  end process;

end architecture rtl;
