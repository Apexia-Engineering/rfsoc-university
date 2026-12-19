-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reg_en: a WIDTH-bit register with a load enable and a synchronous reset.
-- RFSoC University, F2 module 14. Given.

library ieee;
use ieee.std_logic_1164.all;

entity reg_en is
  generic (
    WIDTH : positive := 8
  );
  port (
    clk  : in    std_logic;
    rst  : in    std_logic; -- synchronous, active high
    load : in    std_logic; -- copy d into q at this edge
    d    : in    std_logic_vector(WIDTH - 1 downto 0);
    q    : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity reg_en;

architecture rtl of reg_en is

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        q <= (others => '0');
      elsif load = '1' then
        q <= d;
      end if;
    end if;

  end process;

end architecture rtl;
