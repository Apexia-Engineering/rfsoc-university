-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- popcount16: how many bits of a 16-bit word are '1'.
-- RFSoC University, F2 module 12.
--
-- Your turn. Inside the process, start total at zero, then use one
-- for loop over bits'range that adds 1 for every bit that is '1'.
-- Synthesis unrolls the loop into a chain of adders; nothing here runs in time.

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

    total := (others => '0'); -- TODO: the loop goes below this line

    count <= total;

  end process;

end architecture rtl;
