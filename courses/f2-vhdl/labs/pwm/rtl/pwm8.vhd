-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- pwm8: pulse-width modulation with a 256-cycle period.
-- RFSoC University, F2 module 11.
--
-- Three registers and the logic between them:
--   count   counts 0 to 255 and wraps: one period
--   duty_q  copies the duty input only when count wraps, so a period is
--           never cut short or stretched by a change in the middle of it
--   pwm     registered output: '1' for the first duty_q cycles of a period
--
-- Your turn: count is done. Add the two TODO register transfers.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity pwm8 is
  port (
    clk  : in    std_logic;
    rst  : in    std_logic;                    -- synchronous, active high
    duty : in    std_logic_vector(7 downto 0); -- high cycles per period, 0 to 255
    pwm  : out   std_logic
  );
end entity pwm8;

architecture rtl of pwm8 is

  signal count  : unsigned(7 downto 0);
  signal duty_q : unsigned(7 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count  <= (others => '0');
        duty_q <= (others => '0');
        pwm    <= '0';
      else
        count <= count + 1; -- wraps from 255 to 0 by itself

        -- TODO: load duty_q from duty, but only when count is about to wrap

        -- TODO: pwm is '1' while count is below duty_q
        pwm <= '0';
      end if;
    end if;

  end process;

end architecture rtl;
