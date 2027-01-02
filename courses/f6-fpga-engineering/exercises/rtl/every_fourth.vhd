-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- every_fourth: two registers that load once every four clocks. The path between
-- them may take four clock periods. RFSoC University, F6 module 13, timing puzzle.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity every_fourth is
  port (
    clk   : in    std_logic;
    level : in    std_logic;
    tick  : out   std_logic;
    a     : out   std_logic;
    b     : out   std_logic
  );
end entity every_fourth;

architecture rtl of every_fourth is

  signal phase  : unsigned(1 downto 0) := "00";
  signal tick_i : std_logic;
  signal a_i    : std_logic            := '0';
  signal b_i    : std_logic            := '0';

begin

  tick_i <= '1' when phase = 3 else
            '0';

  process (clk)
  begin

    if rising_edge(clk) then
      phase <= phase + 1;
      if tick_i = '1' then
        a_i <= level;
        b_i <= a_i; -- the slow logic would sit here
      end if;
    end if;

  end process;

  tick <= tick_i;
  a    <= a_i;
  b    <= b_i;

end architecture rtl;
