-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- rate_strobe: a clock enable that is high for NUM of every DEN clocks, as evenly as possible.
-- RFSoC University, F7 module 6.
--
-- Your turn. This version divides by a whole number, so it only works when DEN is a multiple of
-- NUM. Make phase grow by NUM every clock instead. When it would reach DEN, take DEN away, keep
-- what is left over, and raise strobe.
--
--   Use it as the enable of registers that stay on clk. That gives you a slower rate without a
--   second clock: 2 of every 5 clocks at 307.2 MHz is 122.88 million enables a second.
--   NUM must not be larger than DEN. strobe is registered, so it can fan out at full speed.

library ieee;
use ieee.std_logic_1164.all;

entity rate_strobe is
  generic (
    NUM : positive := 2;
    DEN : positive := 5
  );
  port (
    clk    : in    std_logic;
    rst    : in    std_logic; -- synchronous
    strobe : out   std_logic
  );
end entity rate_strobe;

architecture rtl of rate_strobe is

  signal phase : natural range 0 to DEN - 1 := 0; -- how far into the next enable, in units of 1/DEN

begin

  process (clk)
  begin

    if rising_edge(clk) then
      strobe <= '0';
      if rst = '1' then
        phase <= 0;
      else
        if phase = DEN / NUM - 1 then
          phase  <= 0;
          strobe <= '1';
        else
          phase <= phase + 1;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
