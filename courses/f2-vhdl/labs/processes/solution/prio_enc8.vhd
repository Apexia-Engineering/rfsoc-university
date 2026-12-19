-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- prio_enc8: index of the highest request that is set.
-- RFSoC University, F2 module 5 (reference answer).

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

    valid <= '1'; -- defaults: every path assigns both outputs
    idx   <= "000";

    if req(7) = '1' then
      idx <= "111";
    elsif req(6) = '1' then
      idx <= "110";
    elsif req(5) = '1' then
      idx <= "101";
    elsif req(4) = '1' then
      idx <= "100";
    elsif req(3) = '1' then
      idx <= "011";
    elsif req(2) = '1' then
      idx <= "010";
    elsif req(1) = '1' then
      idx <= "001";
    elsif req(0) = '1' then
      idx <= "000";
    else
      valid <= '0';
    end if;

  end process;

end architecture rtl;
