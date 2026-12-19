-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- prio_enc8: index of the highest request that is set.
-- RFSoC University, F2 module 5.
--
-- Your turn. Inside the process, use one if ... elsif ... else chain so that:
--   idx   is the number of the highest bit of req that is '1' (req(7) wins);
--   valid is '1' when any bit of req is '1', and '0' when req is all zeros.
-- Assign both outputs on every path through the process (module 7 says why).

library ieee;
use ieee.std_logic_1164.all;

entity prio_enc8 is
  port (
    req   : in    std_logic_vector(7 downto 0);
    idx   : out   std_logic_vector(2 downto 0); -- highest set bit of req
    valid : out   std_logic                     -- '0' when no bit of req is set
  );
end entity prio_enc8;

architecture rtl of prio_enc8 is

begin

  process (all)
  begin

    idx   <= "000"; -- TODO: replace with the if chain
    valid <= '0';

  end process;

end architecture rtl;
