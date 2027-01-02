-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_dut with AXI4-Stream on both sides. Every sample accepted comes out once, filtered, in
-- order, with its TLAST, however often the receiver says "not now".
--
-- It works while the receiver is always ready, except for TLAST. Make it work when it is not.

library ieee;
  use ieee.std_logic_1164.all;

entity axis_fir is
  generic (
    LATENCY : positive := 5 -- of fir_dut, in enabled clocks
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic; -- synchronous, active low
    s_axis_tdata  : in    std_logic_vector(15 downto 0);
    s_axis_tvalid : in    std_logic;
    s_axis_tlast  : in    std_logic;
    s_axis_tready : out   std_logic;
    m_axis_tdata  : out   std_logic_vector(15 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tlast  : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity axis_fir;

architecture rtl of axis_fir is

  signal reset  : std_logic;
  signal enable : std_logic;

begin

  reset <= not aresetn;

  -- Your turn: when may the filter move, and when must it freeze? The generated filter stops
  -- every register while clk_enable is low, so one enable is all you need.
  enable        <= '1';
  s_axis_tready <= '1';

  -- Your turn: TLAST has to leave with the sample it came in with, latency enabled clocks later.
  m_axis_tlast <= s_axis_tlast;

  u_dut : entity work.fir_dut
    port map (
      clk        => aclk,
      reset      => reset,
      clk_enable => enable,
      datain     => s_axis_tdata,
      validin    => s_axis_tvalid,
      ce_out     => open,
      dataout    => m_axis_tdata,
      validout   => m_axis_tvalid
    );

end architecture rtl;
