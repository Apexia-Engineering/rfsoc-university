-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fx_mul: multiplies two Q1.15 numbers and returns a Q1.15 result,
-- rounded to nearest and saturated. RFSoC University, F2 module 15.
--
-- Q1.15 is a 16-bit signed number with 15 fraction bits: it covers
-- -1.0 to 1.0 - 2**-15. ADC samples on the RFSoC arrive in formats like this.
--
-- Your turn: the conversions in are done. Multiply, then resize the product
-- back to Q1.15 with fixed_saturate and fixed_round, and convert it to y.

library ieee;
use ieee.std_logic_1164.all;
use ieee.fixed_float_types.all;
use ieee.fixed_pkg.all;

entity fx_mul is
  port (
    a : in    std_logic_vector(15 downto 0); -- Q1.15
    b : in    std_logic_vector(15 downto 0); -- Q1.15
    y : out   std_logic_vector(15 downto 0)  -- Q1.15, a * b rounded and saturated
  );
end entity fx_mul;

architecture rtl of fx_mul is

  signal a_fx : sfixed(0 downto -15);
  signal b_fx : sfixed(0 downto -15);
  signal p_fx : sfixed(1 downto -30); -- the full product: no bit is lost here

begin

  a_fx <= to_sfixed(a, a_fx);
  b_fx <= to_sfixed(b, b_fx);
  p_fx <= (others => '0'); -- TODO: the product
  y    <= (others => '0'); -- TODO: resize, then to_slv

end architecture rtl;
