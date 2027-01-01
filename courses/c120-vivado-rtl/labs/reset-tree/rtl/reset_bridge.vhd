-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reset_bridge: into reset at once, out of reset on a clock edge.
-- RFSoC University, 120 module 8. Complete: you use it in reset_tree.
--
--   good_n      low puts the domain in reset, with or without a clock. It may come from anywhere
--   aresetn     high HOLD clocks after good_n has been high for SYNC clocks

library ieee;
  use ieee.std_logic_1164.all;

entity reset_bridge is
  generic (
    SYNC : positive := 4;
    HOLD : positive := 16
  );
  port (
    clk     : in    std_logic;
    good_n  : in    std_logic;
    aresetn : out   std_logic
  );
end entity reset_bridge;

architecture rtl of reset_bridge is

  signal sync_ff : std_logic_vector(SYNC - 1 downto 0);
  signal sync_n  : std_logic;
  signal held    : natural range 0 to HOLD - 1;

  attribute async_reg : string;
  attribute async_reg of sync_ff : signal is "TRUE";

begin

  process (clk, good_n)
  begin

    if good_n = '0' then
      sync_ff <= (others => '0');
    elsif rising_edge(clk) then
      sync_ff <= sync_ff(SYNC - 2 downto 0) & '1';
    end if;

  end process;

  sync_n <= sync_ff(SYNC - 1); -- falls at once, rises on a clock edge

  process (clk, sync_n)
  begin

    if sync_n = '0' then
      held    <= 0;
      aresetn <= '0';
    elsif rising_edge(clk) then
      if held = HOLD - 1 then
        aresetn <= '1';
      else
        held <= held + 1;
      end if;
    end if;

  end process;

end architecture rtl;
