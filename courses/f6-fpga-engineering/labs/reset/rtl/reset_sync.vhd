-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reset_sync: in reset at once, out of reset on a clock edge.
-- RFSoC University, F6 module 15. Your job.
--
-- arst must set every flip-flop in the chain without waiting for a clock. When arst
-- lets go, a 0 should walk down the chain, so rst falls STAGES clocks later, just
-- after an edge. The chain must also start at 1 when the FPGA is configured.
--
-- This starter passes arst straight through.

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

  signal chain : std_logic_vector(STAGES - 1 downto 0);

  attribute async_reg : string;
  attribute async_reg of chain : signal is "TRUE";

begin

  process (clk)
  begin

    if rising_edge(clk) then
      chain <= chain(STAGES - 2 downto 0) & arst;
    end if;

  end process;

  rst <= arst;

end architecture rtl;
