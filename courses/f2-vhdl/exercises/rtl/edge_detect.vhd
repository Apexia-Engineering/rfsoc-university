-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- edge_detect: one-cycle pulse on each rising edge of a synchronous input.
-- RFSoC University, F2 module 7. tools/check_waves.py simulates this file to
-- prove the answer to the edge-detect timing puzzle.

library ieee;
use ieee.std_logic_1164.all;

entity edge_detect is
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous, active high
    btn   : in    std_logic; -- already synchronous to clk
    btn_q : out   std_logic; -- btn, one clock later
    rise  : out   std_logic  -- high for the one cycle where btn goes 0 to 1
  );
end entity edge_detect;

architecture rtl of edge_detect is

  signal last : std_logic := '0';

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        last <= '0';
      else
        last <= btn;
      end if;
    end if;

  end process;

  btn_q <= last;
  rise  <= btn and not last;

end architecture rtl;
