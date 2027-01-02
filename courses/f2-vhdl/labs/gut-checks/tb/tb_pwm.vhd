-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- tb_pwm: the high and low time of six PWM periods. F2 module 11, gut check.
-- duty is DUTY_A, then changes to DUTY_B 100 cycles into the third period.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_pwm is
  generic (
    DUTY_A : natural := 255;
    DUTY_B : natural := 255
  );
end entity tb_pwm;

architecture sim of tb_pwm is

  signal clk  : std_logic                    := '0';
  signal rst  : std_logic                    := '1';
  signal duty : std_logic_vector(7 downto 0) := std_logic_vector(to_unsigned(DUTY_A, 8));
  signal pwm  : std_logic;
  signal done : boolean                      := false;

begin

  dut : entity work.pwm8
    port map (
      clk  => clk,
      rst  => rst,
      duty => duty,
      pwm  => pwm
    );

  clk <= not clk after 5 ns when not done;

  process is

    variable high : natural;

  begin

    write(output, "period  duty input  high  low" & LF);
    wait until falling_edge(clk);
    rst <= '0';
    wait until rising_edge(pwm); -- the first period with a loaded duty

    for period in 1 to 6 loop

      high := 0;

      for cycle in 0 to 255 loop

        wait until falling_edge(clk);
        high := high + 1 when pwm = '1' else high;

        if period = 3 and cycle = 100 then
          duty <= std_logic_vector(to_unsigned(DUTY_B, 8));
        end if;

      end loop;

      write(output, justify(to_string(period), right, 4)
            & justify(to_string(to_integer(unsigned(duty))), right, 13)
            & justify(to_string(high), right, 6) & justify(to_string(256 - high), right, 5) & LF);

    end loop;

    done <= true;
    wait;

  end process;

end architecture sim;
