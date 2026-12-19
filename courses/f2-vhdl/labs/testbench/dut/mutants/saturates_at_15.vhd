-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- updown: a 4-bit up/down counter. RFSoC University, F2 module 13.
-- Broken on purpose (saturates_at_15): a good testbench fails on this file.
--
--   rst = '1'              count becomes 0 (synchronous; wins over en)
--   en = '1' and up = '1'  count + 1, wrapping from 15 to 0
--   en = '1' and up = '0'  count - 1, wrapping from 0 to 15
--   en = '0'               count holds

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity updown is
  port (
    clk   : in    std_logic;
    rst   : in    std_logic;
    en    : in    std_logic;
    up    : in    std_logic;
    count : out   unsigned(3 downto 0)
  );
end entity updown;

architecture rtl of updown is

  signal count_q : unsigned(3 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        count_q <= (others => '0');
      elsif en = '1' then
        if up = '1' then
          if count_q /= 15 then
            count_q <= count_q + 1;
          end if;
        else
          count_q <= count_q - 1;
        end if;
      end if;
    end if;

  end process;

  count <= count_q;

end architecture rtl;
