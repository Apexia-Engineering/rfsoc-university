-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- word_pack: collect RATIO samples into one wide word, the oldest in the lowest bits.
-- RFSoC University, 120 module 9 (your turn).
--
-- The input is a converter stream: it cannot wait, so there is no TREADY anywhere.
-- A word comes out every RATIO valid samples. Gaps in s_tvalid are allowed.

library ieee;
  use ieee.std_logic_1164.all;

entity word_pack is
  generic (
    WIDTH : positive := 32;
    RATIO : positive := 4
  );
  port (
    aclk     : in    std_logic;
    aresetn  : in    std_logic;
    s_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_tvalid : in    std_logic;
    m_tdata  : out   std_logic_vector(WIDTH * RATIO - 1 downto 0);
    m_tvalid : out   std_logic
  );
end entity word_pack;

architecture rtl of word_pack is

  signal count : natural range 0 to RATIO - 1;
  signal word  : std_logic_vector(WIDTH * RATIO - 1 downto 0);

begin

  process (aclk)
  begin

    if rising_edge(aclk) then
      if aresetn = '0' then
        count    <= 0;
        m_tvalid <= '0';
      else
        m_tvalid <= '0';
        if s_tvalid = '1' then
          if count = RATIO - 1 then
            count    <= 0;
            m_tvalid <= '1';
          else
            count <= count + 1;
          end if;
        end if;
      end if;
    end if;

  end process;

  -- Your turn. This shift looks natural and is wrong: it leaves the oldest sample on top.
  process (aclk)
  begin

    if rising_edge(aclk) then
      if s_tvalid = '1' then
        word <= word(WIDTH * (RATIO - 1) - 1 downto 0) & s_tdata;
      end if;
    end if;

  end process;

  m_tdata <= word;

end architecture rtl;
