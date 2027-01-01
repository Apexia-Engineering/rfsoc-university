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

  -- At each flip of the gate, keep the count and start again. This clock edge belongs to the new
  -- count, so that starts at 1. Start at 0 and every result is one too small.
  measured : process (meas_clk)
  begin

    if rising_edge(meas_clk) then
      gate_sync <= gate_sync(1 downto 0) & gate_flip;
      if gate_sync(2) /= gate_sync(1) then
        held      <= count;
        held_flip <= not held_flip;
        count     <= to_unsigned(1, count'length);
      else
        count <= count + 1;
      end if;
    end if;

  end process measured;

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
