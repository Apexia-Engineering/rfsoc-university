-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- The logic of module 3 with an ILA on the worker. One component and one instance are new, and they
-- run on the same clock as everything they watch.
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

  -- build.tcl makes this core from AMD's ILA. A probe is always a vector, even for one bit.
  component ila_worker is
    port (
      clk    : in    std_logic;
      probe0 : in    std_logic_vector(0 downto 0);
      probe1 : in    std_logic_vector(9 downto 0);
      probe2 : in    std_logic_vector(31 downto 0);
      probe3 : in    std_logic_vector(0 downto 0);
      probe4 : in    std_logic_vector(9 downto 0)
    );
  end component ila_worker;

begin

  watch : component ila_worker
    port map (
      clk       => clk,
      probe0(0) => busy,
      probe1    => std_logic_vector(rd_addr),
      probe2    => rd_data,
      probe3(0) => wr_en,
      probe4    => std_logic_vector(wr_addr)
    );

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
