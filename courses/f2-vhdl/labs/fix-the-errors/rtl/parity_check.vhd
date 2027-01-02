-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- parity_check: flags a 4-bit word whose even-parity bit does not match.
-- RFSoC University, F2 module 2.
--
-- This file has six mistakes in it. Fix them one at a time:
--   make compile
-- prints the errors GHDL reports. Fix the first one and run it again.
-- The tests expect the ports to be called data, parity_in and error_out.

library ieee;
use ieee.std_logic_1164.all;

entity parity_check is
  port (
    data       : in    std_logic_vector(3 downto 0);
    parity__in : in    std_logic; -- even parity bit sent with data
    buffer     : out   std_logic  -- '1' when data and parity_in disagree
  )
end entity parity_check;

architecture rtl of parity_check is

  signal ones_odd_ : std_logic; -- '1' when data holds an odd number of ones

begin

  ones_odd  = data(0) xor data(1) xor data(2) xor data(3);
  error_out <= ones_odd xor parity_in;

end architecture behave;
