-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Brings an active-low reset into a clock domain. The output falls at once, with
-- no clock needed, and rises only on a clock edge, STAGES edges after the input.

library ieee;
use ieee.std_logic_1164.all;

entity reset_sync is
  generic (
    STAGES : positive range 2 to 8 := 3
  );
  port (
    clk    : in    std_logic;
    arst_n : in    std_logic;  -- from anywhere: another clock, a pin, the PS
    rst_n  : out   std_logic
  );
end entity reset_sync;

architecture rtl of reset_sync is

  signal chain : std_logic_vector(STAGES - 1 downto 0);

  attribute async_reg          : string;
  attribute async_reg of chain : signal is "TRUE";

begin

  shift : process (clk, arst_n)
  begin

    if arst_n = '0' then
      chain <= (others => '0');
    elsif rising_edge(clk) then
      chain <= chain(STAGES - 2 downto 0) & '1';
    end if;

  end process shift;

  rst_n <= chain(STAGES - 1);

end architecture rtl;
