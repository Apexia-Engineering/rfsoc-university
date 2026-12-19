-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- accum: one register transfer, acc <= acc + x, with a clear and an enable.
-- RFSoC University, F2 module 11. tools/check_waves.py simulates this file to
-- prove the answer to the accum timing puzzle.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity accum is
  port (
    clk : in    std_logic;
    clr : in    std_logic; -- synchronous clear, wins over en
    en  : in    std_logic; -- add x at this edge
    x   : in    std_logic_vector(3 downto 0);
    acc : out   std_logic_vector(7 downto 0)
  );
end entity accum;

architecture rtl of accum is

  signal acc_q : unsigned(7 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if clr = '1' then
        acc_q <= (others => '0');
      elsif en = '1' then
        acc_q <= acc_q + unsigned(x);
      end if;
    end if;

  end process;

  acc <= std_logic_vector(acc_q);

end architecture rtl;
