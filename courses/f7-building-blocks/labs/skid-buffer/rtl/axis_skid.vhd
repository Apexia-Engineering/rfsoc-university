-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A skid buffer: one pipeline stage for an AXI4-Stream, in both directions.
-- Every output, s_axis_tready included, must come straight from a flip-flop.
--
-- This version has the registers but not the skid slot. It compiles, it looks
-- right in a quick test, and it loses a beat every time the output stalls.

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

  signal out_free : std_logic;  -- the output register can take a beat

begin

  out_free <= not m_axis_tvalid or m_axis_tready;

  stage : process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        m_axis_tvalid <= '0';
        s_axis_tready <= '0';
      else
        -- Your code: add a skid slot (data, last and a full flag). If a beat is taken while
        -- the output register is busy, put it there and drop s_axis_tready. When the output
        -- is free again, the waiting beat goes first.
        s_axis_tready <= out_free;
        if out_free = '1' then
          m_axis_tdata  <= s_axis_tdata;
          m_axis_tlast  <= s_axis_tlast;
          m_axis_tvalid <= s_axis_tvalid and s_axis_tready;
        end if;
      end if;
    end if;

  end process stage;

end architecture rtl;
