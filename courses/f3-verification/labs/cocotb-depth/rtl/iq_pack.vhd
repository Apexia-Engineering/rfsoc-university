-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- iq_pack: joins a stream of I, Q, I, Q samples into one complex word per pair.
-- RFSoC University, F3 module 3.
--
--   Input: 16-bit samples, I first, then Q. Output: 32 bits, I in the low half, Q in the high half.
--   m_tlast copies the s_tlast of the Q sample. An input packet always has an even length.
--   Both sides follow the AXI4-Stream rules, and with nobody waiting the input never pauses.

library ieee;
use ieee.std_logic_1164.all;

entity iq_pack is
  port (
    clk      : in    std_logic;
    rst      : in    std_logic; -- synchronous, active high
    s_tdata  : in    std_logic_vector(15 downto 0);
    s_tlast  : in    std_logic;
    s_tvalid : in    std_logic;
    s_tready : out   std_logic;
    m_tdata  : out   std_logic_vector(31 downto 0);
    m_tlast  : out   std_logic;
    m_tvalid : out   std_logic;
    m_tready : in    std_logic
  );
end entity iq_pack;

architecture rtl of iq_pack is

  signal i_held : std_logic_vector(15 downto 0);
  signal have_i : std_logic;
  signal full   : std_logic; -- the output register holds a pair

begin

  m_tvalid <= full;
  s_tready <= not have_i or not full or m_tready;

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        have_i <= '0';
        full   <= '0';
      else
        if m_tready = '1' then
          full <= '0';
        end if;
        if s_tvalid = '1' and s_tready = '1' and have_i = '0' then
          i_held <= s_tdata;
          have_i <= '1';
        elsif s_tvalid = '1' and s_tready = '1' then
          m_tdata <= s_tdata & i_held;
          m_tlast <= s_tlast;
          full    <= '1';
          have_i  <= '0';
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
