-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sat_add8: adds two signed 8-bit numbers and clamps the result to -128..127.
-- RFSoC University, F2 module 8 (reference answer).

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

  constant MAX_8 : signed(7 downto 0) := to_signed(127, 8);
  constant MIN_8 : signed(7 downto 0) := to_signed(-128, 8);

  signal sum : signed(8 downto 0); -- one bit wider, so the sum cannot overflow

begin

  sum <= resize(signed(a), 9) + resize(signed(b), 9);

  process (all)
  begin

    if sum > resize(MAX_8, 9) then
      y   <= std_logic_vector(MAX_8);
      sat <= '1';
    elsif sum < resize(MIN_8, 9) then
      y   <= std_logic_vector(MIN_8);
      sat <= '1';
    else
      y   <= std_logic_vector(sum(7 downto 0));
      sat <= '0';
    end if;

  end process;

end architecture rtl;
