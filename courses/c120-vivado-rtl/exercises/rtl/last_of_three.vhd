-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- TLAST on every third beat, for a timing puzzle in 120 module 7.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity last_of_three is
  port (
    clk    : in    std_logic;
    rst    : in    std_logic;
    tvalid : in    std_logic;
    tready : in    std_logic;
    count  : out   std_logic_vector(1 downto 0);
    tlast  : out   std_logic
  );
end entity last_of_three;

architecture rtl of last_of_three is

begin

  tlast <= '1' when unsigned(count) = 2 else
           '0';

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count <= "00";
      elsif tvalid = '1' and tready = '1' then
        count <= "00" when tlast = '1' else
                 std_logic_vector(unsigned(count) + 1);
      end if;
    end if;

  end process;

end architecture rtl;
