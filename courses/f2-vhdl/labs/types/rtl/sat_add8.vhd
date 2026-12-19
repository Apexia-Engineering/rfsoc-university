-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sat_add8: adds two signed 8-bit numbers and clamps the result to -128..127.
-- RFSoC University, F2 module 8.
--
-- Your turn. The ports are std_logic_vector, as they usually are at a block's
-- edge. Inside, the numbers are signed. Steps:
--   1. convert a and b to signed and resize them to 9 bits, so their sum fits;
--   2. add them into sum;
--   3. if sum is above 127, output 127; below -128, output -128; otherwise
--      the low 8 bits of sum. Set sat to '1' when you clamped.
-- Every conversion you need is in the table on the lesson page.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity sat_add8 is
  port (
    a   : in    std_logic_vector(7 downto 0); -- signed, two's complement
    b   : in    std_logic_vector(7 downto 0); -- signed, two's complement
    y   : out   std_logic_vector(7 downto 0); -- a + b, clamped
    sat : out   std_logic                     -- '1' when y was clamped
  );
end entity sat_add8;

architecture rtl of sat_add8 is

  signal sum : signed(8 downto 0); -- one bit wider, so the sum cannot overflow

begin

  sum <= (others => '0'); -- TODO: step 2
  y   <= a;               -- TODO: step 3
  sat <= '0';

end architecture rtl;
