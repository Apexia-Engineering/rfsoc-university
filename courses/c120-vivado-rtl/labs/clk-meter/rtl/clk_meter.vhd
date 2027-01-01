-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Measures a clock against another clock. Counts how many rising edges of meas_clk fit into GATE
-- clocks of ref_clk, over and over, and shows the latest count to logic on a third clock, bus_clk.
--
--   frequency of meas_clk = edges / GATE x frequency of ref_clk
--
-- `updates` goes up by one with every new count. If it stands still, one of the clocks is dead.
-- No count ever crosses a clock domain while it can change: only one toggling bit does, and the
-- count has been still for most of a gate time when the other side looks at it.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity clk_meter is
  generic (
    GATE : positive := 1_000_000
  );
  port (
    ref_clk  : in    std_logic;
    meas_clk : in    std_logic;
    bus_clk  : in    std_logic;
    edges    : out   unsigned(23 downto 0);
    updates  : out   unsigned(7 downto 0)
  );
end entity clk_meter;

architecture rtl of clk_meter is

  signal gate_div  : natural range 0 to GATE - 1  := 0;
  signal gate_flip : std_logic                    := '0'; -- changes once every GATE clocks
  signal gate_sync : std_logic_vector(2 downto 0) := (others => '0');
  signal count     : unsigned(23 downto 0)        := (others => '0');
  signal held      : unsigned(23 downto 0)        := (others => '0');
  signal held_flip : std_logic                    := '0'; -- changes when `held` has a new count
  signal held_sync : std_logic_vector(2 downto 0) := (others => '0');

  signal edges_i   : unsigned(23 downto 0) := (others => '0');
  signal updates_i : unsigned(7 downto 0)  := (others => '0');

  attribute async_reg              : string;
  attribute async_reg of gate_sync : signal is "TRUE";
  attribute async_reg of held_sync : signal is "TRUE";

begin

  reference : process (ref_clk)
  begin

    if rising_edge(ref_clk) then
      if gate_div = GATE - 1 then
        gate_div  <= 0;
        gate_flip <= not gate_flip;
      else
        gate_div <= gate_div + 1;
      end if;
    end if;

  end process reference;

  -- Your code: one process on meas_clk.
  --   1. Bring gate_flip over with gate_sync: three flip-flops in a row. Two make it safe to look
  --      at, and the third lets you see that it changed.
  --   2. Count every edge of meas_clk.
  --   3. When the gate has flipped: put the count into `held`, flip held_flip, start again.
  --      The edge that starts again is an edge too. Which number does the count start at?

  reader : process (bus_clk)
  begin

    if rising_edge(bus_clk) then
      held_sync <= held_sync(1 downto 0) & held_flip;
      if held_sync(2) /= held_sync(1) then
        edges_i   <= held;
        updates_i <= updates_i + 1;
      end if;
    end if;

  end process reader;

  edges   <= edges_i;
  updates <= updates_i;

end architecture rtl;
