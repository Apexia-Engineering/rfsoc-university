-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- player_path: dac_player and its waveform_ram, as the block design connects them.
-- RFSoC University, 120 module 12. Given, for the tests.

library ieee;
use ieee.std_logic_1164.all;

entity player_path is
  generic (
    ADDR_WIDTH : positive := 6
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    enable        : in    std_logic;
    last          : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    playing       : out   std_logic;
    loop_start    : out   std_logic;
    a_clk         : in    std_logic;
    a_en          : in    std_logic;
    a_we          : in    std_logic_vector(3 downto 0);
    a_addr        : in    std_logic_vector(ADDR_WIDTH + 1 downto 0);
    a_din         : in    std_logic_vector(31 downto 0);
    a_dout        : out   std_logic_vector(31 downto 0);
    m_axis_tdata  : out   std_logic_vector(31 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity player_path;

architecture rtl of player_path is

  signal ram_en   : std_logic;
  signal ram_addr : std_logic_vector(ADDR_WIDTH - 1 downto 0);
  signal ram_data : std_logic_vector(31 downto 0);

begin

  u_ram : entity work.waveform_ram
    generic map (
      ADDR_WIDTH => ADDR_WIDTH
    )
    port map (
      a_clk  => a_clk,
      a_rst  => '0',
      a_en   => a_en,
      a_we   => a_we,
      a_addr => a_addr,
      a_din  => a_din,
      a_dout => a_dout,
      b_clk  => aclk,
      b_en   => ram_en,
      b_addr => ram_addr,
      b_data => ram_data
    );

  u_player : entity work.dac_player
    generic map (
      WIDTH        => 32,
      ADDR_WIDTH   => ADDR_WIDTH,
      READ_LATENCY => 2
    )
    port map (
      aclk          => aclk,
      aresetn       => aresetn,
      enable        => enable,
      last          => last,
      playing       => playing,
      loop_start    => loop_start,
      ram_en        => ram_en,
      ram_addr      => ram_addr,
      ram_data      => ram_data,
      m_axis_tdata  => m_axis_tdata,
      m_axis_tvalid => m_axis_tvalid,
      m_axis_tready => m_axis_tready
    );

end architecture rtl;
