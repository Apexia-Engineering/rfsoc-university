-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sig_var: the same two lines with a signal and with a variable.
-- RFSoC University, F2 module 8. tools/check_waves.py simulates this file to
-- prove the answer to the sig-var timing puzzle.

library ieee;
use ieee.std_logic_1164.all;

entity sig_var is
  port (
    clk   : in    std_logic;
    d     : in    std_logic;
    q_var : out   std_logic; -- through a variable: one flip-flop
    q_sig : out   std_logic  -- through a signal: two flip-flops
  );
end entity sig_var;

architecture rtl of sig_var is

  signal s : std_logic;

begin

  process (clk)

    variable v : std_logic;

  begin

    if rising_edge(clk) then
      v     := d;            -- takes the new value now
      q_var <= v;

      s     <= d;            -- takes the new value when the process suspends
      q_sig <= s;            -- so this reads the value s had before this edge
    end if;

  end process;

end architecture rtl;
