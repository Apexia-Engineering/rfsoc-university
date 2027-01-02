-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reset_sync: in reset at once, out of reset on a clock edge.
-- RFSoC University, F6 module 15 (reference answer).
--
-- arst sets every flip-flop in the chain without waiting for a clock. When arst lets
-- go, a 0 walks down the chain, so rst falls STAGES clocks later, just after an edge.
-- The chain also starts at 1 when the FPGA is configured, so rst is high for the
-- first STAGES clocks even if arst never moves.

library ieee;
use ieee.std_logic_1164.all;

entity reset_sync is
  generic (
    STAGES : positive := 4
  );
  port (
    clk  : in    std_logic;
    arst : in    std_logic; -- asynchronous, active high
    rst  : out   std_logic  -- high at once, low on a clock edge
  );
end entity reset_sync;

architecture rtl of reset_sync is

  signal chain : std_logic_vector(STAGES - 1 downto 0) := (others => '1');

  attribute async_reg : string;
  attribute async_reg of chain : signal is "TRUE";

begin

  process (clk, arst)
  begin

    if arst = '1' then
      chain <= (others => '1');
    elsif rising_edge(clk) then
      chain <= chain(STAGES - 2 downto 0) & '0';
    end if;

  end process;

  rst <= chain(STAGES - 1);

end architecture rtl;
