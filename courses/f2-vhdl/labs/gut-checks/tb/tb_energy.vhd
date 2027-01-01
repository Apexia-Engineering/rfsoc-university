-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_energy: five loud samples in a row. F2 module 8, gut check.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_energy is
end entity tb_energy;

architecture sim of tb_energy is

  signal clk   : std_logic           := '0';
  signal clr   : std_logic           := '1';
  signal x     : signed(15 downto 0) := to_signed(30000, 16);
  signal total : integer;

begin

  dut : entity work.energy
    port map (
      clk   => clk,
      clr   => clr,
      x     => x,
      total => total
    );

  process is
  begin

    for i in 0 to 5 loop

      wait for 5 ns;
      clk <= '1';
      wait for 1 ns;
      write(output, "after sample " & to_string(i) & ": total = " & to_string(total) & LF);
      clr <= '0';
      wait for 4 ns;
      clk <= '0';

    end loop;

    wait;

  end process;

end architecture sim;
