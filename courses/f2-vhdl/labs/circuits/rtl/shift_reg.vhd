-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- shift_reg: a WIDTH-bit shift register with a synchronous parallel load.
-- RFSoC University, F2 module 14.
--
--   load = '1'               q becomes d
--   load = '0', shift = '1'  q moves one place toward the MSB; sin enters at q(0)
--   otherwise                q holds
--   sout is q(WIDTH - 1), the bit that leaves next
--
-- Your turn: write the process body. Use the concatenation operator to shift,
-- and keep everything inside rising_edge(clk). WIDTH can be anything from 2 up,
-- so do not write any number where WIDTH belongs.

library ieee;
use ieee.std_logic_1164.all;

entity shift_reg is
  generic (
    WIDTH : positive := 8
  );
  port (
    clk   : in    std_logic;
    load  : in    std_logic;
    shift : in    std_logic;
    d     : in    std_logic_vector(WIDTH - 1 downto 0);
    sin   : in    std_logic;
    q     : out   std_logic_vector(WIDTH - 1 downto 0);
    sout  : out   std_logic
  );
end entity shift_reg;

architecture rtl of shift_reg is

  signal q_r : std_logic_vector(WIDTH - 1 downto 0);

begin

  process (clk)
  begin

  -- TODO

  end process;

  q    <= q_r;
  sout <= q_r(WIDTH - 1);

end architecture rtl;
