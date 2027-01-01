-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- F7 module 8 timing puzzle: the skid buffer from the skid-buffer lab, 4 bits wide, with an
-- active-high reset and without TLAST.

library ieee;
use ieee.std_logic_1164.all;

entity skid_puzzle is
  port (
    clk      : in    std_logic;
    rst      : in    std_logic;
    s_tvalid : in    std_logic;
    s_tdata  : in    std_logic_vector(3 downto 0);
    s_tready : out   std_logic;
    m_tvalid : out   std_logic;
    m_tdata  : out   std_logic_vector(3 downto 0);
    m_tready : in    std_logic
  );
end entity skid_puzzle;

architecture rtl of skid_puzzle is

  signal aresetn : std_logic;

begin

  aresetn <= not rst;

  stage : entity work.axis_skid
    generic map (
      WIDTH => 4
    )
    port map (
      aclk          => clk,
      aresetn       => aresetn,
      s_axis_tdata  => s_tdata,
      s_axis_tlast  => '0',
      s_axis_tvalid => s_tvalid,
      s_axis_tready => s_tready,
      m_axis_tdata  => m_tdata,
      m_axis_tlast  => open,
      m_axis_tvalid => m_tvalid,
      m_axis_tready => m_tready
    );

end architecture rtl;
