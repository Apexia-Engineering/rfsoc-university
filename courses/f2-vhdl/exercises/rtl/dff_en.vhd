-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- dff_en: one D flip-flop with a synchronous reset and a clock enable.
-- RFSoC University, F2 module 7. tools/check_waves.py simulates this file to
-- prove the answer to the dff-enable timing puzzle.

library ieee;
use ieee.std_logic_1164.all;

entity dff_en is
  port (
    clk : in    std_logic;
    rst : in    std_logic; -- synchronous, active high
    en  : in    std_logic; -- load d when high, hold otherwise
    d   : in    std_logic;
    q   : out   std_logic
  );
end entity dff_en;

architecture rtl of dff_en is

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        q <= '0';
      elsif en = '1' then
        q <= d;
      end if;
    end if;

  end process;

end architecture rtl;
