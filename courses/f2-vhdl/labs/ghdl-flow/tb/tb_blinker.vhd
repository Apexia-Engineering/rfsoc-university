-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_blinker: runs blinker with a short half period and checks every toggle.

library ieee;
use ieee.std_logic_1164.all;

entity tb_blinker is
end entity tb_blinker;

architecture sim of tb_blinker is

  constant PERIOD      : time     := 10 ns;
  constant HALF_PERIOD : positive := 4;

  signal clk  : std_logic := '0';
  signal rst  : std_logic := '1';
  signal led  : std_logic;
  signal done : boolean   := false;

begin

  dut : entity work.blinker
    generic map (
      HALF_PERIOD => HALF_PERIOD
    )
    port map (
      clk => clk,
      rst => rst,
      led => led
    );

  clk <= not clk after PERIOD / 2 when not done;

  stimulus : process is
  begin

    wait until rising_edge(clk);
    rst <= '0';

    for toggle in 1 to 4 loop

      for cycle in 1 to HALF_PERIOD loop

        wait until rising_edge(clk);

      end loop;

      wait for 1 ns;
      report "toggle " & integer'image(toggle) & ": led = " & std_logic'image(led);
      assert (led = '1') = (toggle mod 2 = 1)
        report "led did not toggle after " & integer'image(HALF_PERIOD) & " cycles"
        severity error;

    end loop;

    report "tb_blinker PASS";
    done <= true;
    wait;

  end process stimulus;

end architecture sim;
