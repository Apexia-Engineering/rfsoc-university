-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A skid buffer: one pipeline stage for an AXI4-Stream, in both directions.
-- Every output, s_axis_tready included, comes straight from a flip-flop, and it
-- still moves one beat per clock.

library ieee;
use ieee.std_logic_1164.all;

entity axis_skid is
  generic (
    WIDTH : positive := 32
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tlast  : in    std_logic;
    s_axis_tvalid : in    std_logic;
    s_axis_tready : out   std_logic;
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tlast  : out   std_logic;
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity axis_skid;

architecture rtl of axis_skid is

  -- The skid slot holds the one beat that arrives in the clock in which the
  -- output stalls, before the source can have seen tready go low.
  signal skid_data : std_logic_vector(WIDTH - 1 downto 0);
  signal skid_last : std_logic;
  signal skid_full : std_logic;
  signal out_free  : std_logic;  -- the output register can take a beat

begin

  out_free <= not m_axis_tvalid or m_axis_tready;

  stage : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        m_axis_tvalid <= '0';
        skid_full     <= '0';
        s_axis_tready <= '0';
      elsif out_free = '1' then
        if skid_full = '1' then                              -- the waiting beat goes first
          m_axis_tdata  <= skid_data;
          m_axis_tlast  <= skid_last;
          m_axis_tvalid <= '1';
          skid_full     <= '0';
        else
          m_axis_tdata  <= s_axis_tdata;
          m_axis_tlast  <= s_axis_tlast;
          m_axis_tvalid <= s_axis_tvalid and s_axis_tready;
        end if;
        s_axis_tready <= '1';
      elsif s_axis_tvalid = '1' and s_axis_tready = '1' then
        skid_data     <= s_axis_tdata;                       -- no room in front: step aside
        skid_last     <= s_axis_tlast;
        skid_full     <= '1';
        s_axis_tready <= '0';
      end if;
    end if;

  end process stage;

end architecture rtl;
