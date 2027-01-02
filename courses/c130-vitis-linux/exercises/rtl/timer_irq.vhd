-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A timer's interrupt line, for a timing puzzle in 130 module 5: one status bit, set by the timer and
-- cleared when software reads the status register.

library ieee;
  use ieee.std_logic_1164.all;

entity timer_irq is
  port (
    clk         : in    std_logic;
    tick        : in    std_logic;
    read_status : in    std_logic;
    irq         : out   std_logic
  );
end entity timer_irq;

architecture rtl of timer_irq is

  signal status : std_logic := '0';

begin

  irq <= status;

  process (clk)
  begin

    if rising_edge(clk) then
      if tick = '1' then
        status <= '1';
      elsif read_status = '1' then
        status <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
