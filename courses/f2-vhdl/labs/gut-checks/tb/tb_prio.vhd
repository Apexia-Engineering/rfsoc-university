-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_prio: request, no request, request, no request. F2 module 7, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_prio is
end entity tb_prio;

architecture sim of tb_prio is

  signal req   : std_logic_vector(7 downto 0) := (others => '0');
  signal idx   : std_logic_vector(2 downto 0);
  signal valid : std_logic;

begin

  dut : entity work.prio_enc8
    port map (
      req   => req,
      idx   => idx,
      valid => valid
    );

  process is

    procedure row (
      r : std_logic_vector(7 downto 0)
    ) is
    begin

      req <= r;
      wait for 10 ns;
      write(output, to_string(req) & "    " & to_string(valid) & "    " & to_string(idx) & LF);

    end procedure row;

  begin

    write(output, "req       valid  idx" & LF);
    row("00000000");
    row("00100000");
    row("00000000");
    row("00000010");
    row("00000000");
    wait;

  end process;

end architecture sim;
