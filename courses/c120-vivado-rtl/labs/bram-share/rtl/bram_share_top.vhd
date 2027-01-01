-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The top level of module 3. It has no pins: everything it does, the processor sees.

library ieee;
  use ieee.std_logic_1164.all;

entity bram_share_top is
end entity bram_share_top;

architecture rtl of bram_share_top is

  signal clk        : std_logic;
  signal resetn     : std_logic;
  signal ctrl       : std_logic_vector(31 downto 0);
  signal status     : std_logic_vector(31 downto 0);
  signal bram_en    : std_logic;
  signal bram_we    : std_logic_vector(3 downto 0);
  signal bram_addr  : std_logic_vector(12 downto 0);
  signal bram_wdata : std_logic_vector(31 downto 0);
  signal bram_rdata : std_logic_vector(31 downto 0);

begin

  -- Vivado writes system_wrapper from the block design.
  processor : entity work.system_wrapper
    port map (
      clk        => clk,
      resetn     => resetn,
      ctrl       => ctrl,
      status     => status,
      bram_en    => bram_en,
      bram_we    => bram_we,
      bram_addr  => bram_addr,
      bram_wdata => bram_wdata,
      bram_rdata => bram_rdata
    );

  core : entity work.bram_share
    port map (
      clk        => clk,
      resetn     => resetn,
      ctrl       => ctrl,
      status     => status,
      bram_en    => bram_en,
      bram_we    => bram_we,
      bram_addr  => bram_addr,
      bram_wdata => bram_wdata,
      bram_rdata => bram_rdata
    );

end architecture rtl;
