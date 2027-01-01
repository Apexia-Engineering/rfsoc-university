-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- reset_tree: one reset for each clock of a converter design.
-- RFSoC University, 120 module 8.
--
--   axi_clk   registers, from the PS. Always running
--   rf_clk    the stream clock of a converter tile. Starts when software sets up the clock chips
--   dma_clk   the memory side, from an MMCM. Good when dma_locked is high
--
-- Each output goes low at once when ext_rst_n falls or its clock is not good, and goes high
-- on an edge of its own clock. One domain losing its clock leaves the other two running.

library ieee;
  use ieee.std_logic_1164.all;

entity reset_tree is
  generic (
    SYNC : positive := 4;
    HOLD : positive := 16
  );
  port (
    ext_rst_n  : in    std_logic; -- from the PS, or a button. Belongs to no clock here
    axi_clk    : in    std_logic;
    rf_clk     : in    std_logic;
    rf_good    : in    std_logic; -- the tile has started and its clock is steady
    dma_clk    : in    std_logic;
    dma_locked : in    std_logic; -- locked of the Clocking Wizard

    axi_aresetn : out   std_logic;
    rf_aresetn  : out   std_logic;
    dma_aresetn : out   std_logic
  );
end entity reset_tree;

architecture rtl of reset_tree is

  signal rf_ok  : std_logic;
  signal dma_ok : std_logic;

begin

  rf_ok  <= ext_rst_n and rf_good;
  dma_ok <= ext_rst_n and dma_locked;

  axi_bridge : entity work.reset_bridge
    generic map (
      SYNC => SYNC,
      HOLD => HOLD
    )
    port map (
      clk     => axi_clk,
      good_n  => ext_rst_n,
      aresetn => axi_aresetn
    );

  rf_bridge : entity work.reset_bridge
    generic map (
      SYNC => SYNC,
      HOLD => HOLD
    )
    port map (
      clk     => rf_clk,
      good_n  => rf_ok,
      aresetn => rf_aresetn
    );

  dma_bridge : entity work.reset_bridge
    generic map (
      SYNC => SYNC,
      HOLD => HOLD
    )
    port map (
      clk     => dma_clk,
      good_n  => dma_ok,
      aresetn => dma_aresetn
    );

end architecture rtl;
