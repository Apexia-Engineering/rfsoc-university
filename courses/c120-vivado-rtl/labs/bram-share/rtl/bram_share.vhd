-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The logic of module 3: the two buffers and the worker. Everything here runs on one clock.
--   ctrl   bit 0  start: a run begins when this goes from 0 to 1
--   status bit 0  busy,  bit 1  done,  bits 31 to 16  clocks the last run took

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity bram_share is
  port (
    clk        : in    std_logic;
    resetn     : in    std_logic;
    ctrl       : in    std_logic_vector(31 downto 0);
    status     : out   std_logic_vector(31 downto 0);
    bram_en    : in    std_logic;
    bram_we    : in    std_logic_vector(3 downto 0);
    bram_addr  : in    std_logic_vector(12 downto 0);
    bram_wdata : in    std_logic_vector(31 downto 0);
    bram_rdata : out   std_logic_vector(31 downto 0)
  );
end entity bram_share;

architecture rtl of bram_share is

  signal busy    : std_logic;
  signal done    : std_logic;
  signal cycles  : unsigned(15 downto 0);
  signal rd_addr : unsigned(9 downto 0);
  signal rd_data : std_logic_vector(31 downto 0);
  signal wr_en   : std_logic;
  signal wr_addr : unsigned(9 downto 0);
  signal wr_data : std_logic_vector(31 downto 0);

begin

  ram : entity work.shared_ram
    port map (
      clk      => clk,
      ps_en    => bram_en,
      ps_we    => bram_we,
      ps_addr  => bram_addr,
      ps_wdata => bram_wdata,
      ps_rdata => bram_rdata,
      rd_addr  => rd_addr,
      rd_data  => rd_data,
      wr_en    => wr_en,
      wr_addr  => wr_addr,
      wr_data  => wr_data
    );

  worker : entity work.conj_worker
    port map (
      clk     => clk,
      resetn  => resetn,
      start   => ctrl(0),
      busy    => busy,
      done    => done,
      cycles  => cycles,
      rd_addr => rd_addr,
      rd_data => rd_data,
      wr_en   => wr_en,
      wr_addr => wr_addr,
      wr_data => wr_data
    );

  status <= std_logic_vector(cycles) & x"000" & "00" & done & busy;

end architecture rtl;
