-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- capture_path: axis_capture on the converter's clock, then a FIFO to the memory side's clock.
-- RFSoC University, 120 module 11. Given: the test bench plays the RF-ADC on one end and
-- an AXI DMA on the other.

library ieee;
use ieee.std_logic_1164.all;

entity capture_path is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 5
  );
  port (
    adc_aclk      : in    std_logic;
    adc_aresetn   : in    std_logic;
    arm           : in    std_logic;
    trig_en       : in    std_logic;
    trig          : in    std_logic;
    beats         : in    std_logic_vector(23 downto 0);
    busy          : out   std_logic;
    done          : out   std_logic;
    overflow      : out   std_logic;
    gap           : out   std_logic;
    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tvalid : in    std_logic;
    mem_aclk      : in    std_logic;
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tlast  : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity capture_path;

architecture rtl of capture_path is

  signal cap_tdata  : std_logic_vector(WIDTH - 1 downto 0);
  signal cap_tvalid : std_logic;
  signal cap_tlast  : std_logic;
  signal cap_tready : std_logic;

begin

  -- s_axis_tready stays open: the RF-ADC does not look at it, so nobody does.
  u_capture : entity work.axis_capture
    generic map (
      WIDTH => WIDTH
    )
    port map (
      aclk          => adc_aclk,
      aresetn       => adc_aresetn,
      arm           => arm,
      trig_en       => trig_en,
      trig          => trig,
      beats         => beats,
      busy          => busy,
      done          => done,
      overflow      => overflow,
      gap           => gap,
      s_axis_tdata  => s_axis_tdata,
      s_axis_tvalid => s_axis_tvalid,
      s_axis_tready => open,
      m_axis_tdata  => cap_tdata,
      m_axis_tvalid => cap_tvalid,
      m_axis_tlast  => cap_tlast,
      m_axis_tready => cap_tready
    );

  u_fifo : entity work.axis_fifo
    generic map (
      WIDTH      => WIDTH,
      ADDR_WIDTH => ADDR_WIDTH
    )
    port map (
      s_aclk        => adc_aclk,
      s_axis_tdata  => cap_tdata,
      s_axis_tlast  => cap_tlast,
      s_axis_tvalid => cap_tvalid,
      s_axis_tready => cap_tready,
      m_aclk        => mem_aclk,
      m_axis_tdata  => m_axis_tdata,
      m_axis_tlast  => m_axis_tlast,
      m_axis_tvalid => m_axis_tvalid,
      m_axis_tready => m_axis_tready
    );

end architecture rtl;
