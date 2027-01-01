-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axis_framer: cut an endless stream into packets by adding TLAST.
-- RFSoC University, 120 module 7 (your turn).
--
--   beats   packet length, 1 to 65536. Write beats - 1, so that 16 bits are enough
--
-- TLAST is high together with the last beat of each packet. Data, TVALID and TREADY
-- pass straight through, so this adds no latency and no bubbles.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity axis_framer is
  generic (
    WIDTH : positive := 128
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    beats_minus_1 : in    std_logic_vector(15 downto 0);

    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tvalid : in    std_logic;
    s_axis_tready : out   std_logic;

    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic;
    m_axis_tlast  : out   std_logic
  );
end entity axis_framer;

architecture rtl of axis_framer is

  signal count : unsigned(15 downto 0);                     -- beats of this packet already handed over

begin

  m_axis_tdata  <= s_axis_tdata;
  m_axis_tvalid <= s_axis_tvalid;
  s_axis_tready <= m_axis_tready;

  -- Your turn. This version has two bugs, and both are common:
  --   1. it counts clocks with TVALID high, also while the far side is not ready
  --   2. TLAST comes one beat late
  m_axis_tlast <= '1' when count = unsigned(beats_minus_1) + 1 else
                  '0';

  process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        count <= (others => '0');
      elsif m_axis_tvalid = '1' then
        if m_axis_tlast = '1' then
          count <= (others => '0');
        else
          count <= count + 1;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
