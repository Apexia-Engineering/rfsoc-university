-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- popcount16: how many bits of a 16-bit word are '1'.
-- RFSoC University, F2 module 12 (reference answer).

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity popcount16 is
  port (
    bits  : in    std_logic_vector(15 downto 0);
    count : out   unsigned(4 downto 0) -- 0 to 16
  );
end entity popcount16;

architecture rtl of popcount16 is

begin

  process (all)

    variable total : unsigned(4 downto 0);

  begin

    total := (others => '0');

    for i in bits'range loop

      if bits(i) = '1' then
        total := total + 1;
      end if;

    end loop;

    count <= total;

  end process;

end architecture rtl;
