-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- F7 module 12 timing puzzle: one sticky interrupt bit. Software clears it, a new event sets it,
-- and when both come in the same clock the event wins.

library ieee;
use ieee.std_logic_1164.all;

entity irq_bit is
  port (
    clk      : in    std_logic;
    rst      : in    std_logic;
    event_in : in    std_logic; -- one clock wide
    clear    : in    std_logic; -- software writes 1 to the bit
    pending  : out   std_logic
  );
end entity irq_bit;

architecture rtl of irq_bit is

begin

  sticky : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        pending <= '0';
      else
        pending <= (pending and not clear) or event_in;
      end if;
    end if;

  end process sticky;

end architecture rtl;
