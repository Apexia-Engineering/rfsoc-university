-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The board top level of module 5: pl_clk1 measured against the board's own 100 MHz clock.
--   status  bits 23 to 0 edges of pl_clk1 in 10 ms, bits 31 to 24 number of updates

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

library unisim;
  use unisim.vcomponents.all;

entity clk_meter_top is
  port (
    sys_clk_p : in    std_logic; -- 100 MHz from the Si5395, always running
    sys_clk_n : in    std_logic
  );
end entity clk_meter_top;

architecture rtl of clk_meter_top is

  signal sys_clk_in : std_logic;
  signal sys_clk    : std_logic;
  signal clk        : std_logic;
  signal meas_clk   : std_logic;
  signal edges      : unsigned(23 downto 0);
  signal updates    : unsigned(7 downto 0);
  signal status     : std_logic_vector(31 downto 0);

begin

  sys_clk_ibuf : component ibufds
    port map (
      i  => sys_clk_p,
      ib => sys_clk_n,
      o  => sys_clk_in
    );

  sys_clk_bufg : component bufg
    port map (
      i => sys_clk_in,
      o => sys_clk
    );

  -- Vivado writes system_wrapper from the block design.
  processor : entity work.system_wrapper
    port map (
      clk      => clk,
      meas_clk => meas_clk,
      status   => status
    );

  core : entity work.clk_meter
    port map (
      ref_clk  => sys_clk,
      meas_clk => meas_clk,
      bus_clk  => clk,
      edges    => edges,
      updates  => updates
    );

  status <= std_logic_vector(updates) & std_logic_vector(edges);

end architecture rtl;
