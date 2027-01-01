-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- skewed_bus: wires whose bits take different times to arrive, as routed wires do.
-- RFSoC University, F6 module 9. Given.
--
-- Bit 0 arrives at once and the top bit SKEW_PS later, the others in between.
-- SKEW_PS = 0 is a plain wire, which is what synthesis builds.

library ieee;
use ieee.std_logic_1164.all;

entity skewed_bus is
  generic (
    WIDTH   : positive := 2;
    SKEW_PS : natural  := 0
  );
  port (
    d : in    std_logic_vector(WIDTH - 1 downto 0);
    q : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity skewed_bus;

architecture rtl of skewed_bus is

begin

  gen_wire : if SKEW_PS = 0 generate

    q <= d;

  end generate gen_wire;

  gen_skew : if SKEW_PS > 0 generate

    gen_bit : for i in 0 to WIDTH - 1 generate

      -- transport lets every edge through, however close together.
      q(i) <= transport d(i) after (i * SKEW_PS / (WIDTH - 1)) * 1 ps;

    end generate gen_bit;

  end generate gen_skew;

end architecture rtl;
