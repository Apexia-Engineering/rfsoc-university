-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_dut with AXI4-Stream on both sides. Every sample accepted comes out once, filtered, in
-- order, with its TLAST, however often the receiver says "not now".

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
  signal valid  : std_logic;
  signal last   : std_logic_vector(LATENCY - 1 downto 0);

begin

  reset <= not aresetn;

  -- Move whenever the output register is free to change: it is empty, or it is being taken now.
  enable        <= (not valid) or m_axis_tready;
  s_axis_tready <= enable;
  m_axis_tvalid <= valid;

  -- TLAST takes the same number of steps as the data, and stops with it.
  tlast_delay : process (aclk) is
  begin

    if rising_edge(aclk) then
      if (aresetn = '0') then
        last <= (others => '0');
      elsif (enable = '1') then
        last <= last(LATENCY - 2 downto 0) & (s_axis_tlast and s_axis_tvalid);
      end if;
    end if;

  end process tlast_delay;

  m_axis_tlast <= last(LATENCY - 1);

  u_dut : entity work.fir_dut
    port map (
      clk        => aclk,
      reset      => reset,
      clk_enable => enable,
      datain     => s_axis_tdata,
      validin    => s_axis_tvalid,
      ce_out     => open,
      dataout    => m_axis_tdata,
      validout   => valid
    );

end architecture rtl;
