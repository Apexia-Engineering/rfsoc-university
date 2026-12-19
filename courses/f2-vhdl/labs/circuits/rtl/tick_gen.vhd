-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tick_gen: a one-cycle strobe every DIVIDE clock cycles.
-- RFSoC University, F2 module 14. Given.
--
-- When a design needs something to happen slowly (blink a LED, send a UART
-- bit), make a tick and use it as a clock enable. Do not make a slow clock:
-- a tick stays in the fast clock's domain, needs no timing constraints and
-- uses none of the FPGA's clock buffers. First Steps, appendix D, calls
-- this a toggle.

library ieee;
use ieee.std_logic_1164.all;

entity tick_gen is
  generic (
    DIVIDE : positive := 100 -- clock cycles between ticks
  );
  port (
    clk  : in    std_logic;
    rst  : in    std_logic; -- synchronous, active high
    tick : out   std_logic  -- '1' for one cycle in every DIVIDE
  );
end entity tick_gen;

architecture rtl of tick_gen is

  signal count : natural range 0 to DIVIDE - 1;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      tick <= '0';
      if rst = '1' then
        count <= 0;
      elsif count = DIVIDE - 1 then
        count <= 0;
        tick  <= '1';
      else
        count <= count + 1;
      end if;
    end if;

  end process;

end architecture rtl;
