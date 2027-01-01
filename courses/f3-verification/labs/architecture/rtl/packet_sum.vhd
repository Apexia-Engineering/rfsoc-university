-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- packet_sum: adds up the samples of a packet and sends out one total.
-- Radio engineers call this block "integrate and dump". RFSoC University, F3 module 1.
--
--   A sample moves on a clock edge where s_valid and s_ready are both 1.
--   s_last marks the last sample of a packet. Packets have 1 to 256 samples.
--   One clock after the last sample, m_valid rises with the total on m_sum.
--   m_valid and m_sum then hold until an edge where m_ready is 1.
--   While a total is waiting to be taken, s_ready is 0.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity packet_sum is
  port (
    clk     : in    std_logic;
    rst     : in    std_logic;           -- synchronous, active high
    s_data  : in    signed(15 downto 0);
    s_last  : in    std_logic;
    s_valid : in    std_logic;
    s_ready : out   std_logic;
    m_sum   : out   signed(23 downto 0); -- 16 bits plus 8: 256 samples can never overflow it
    m_valid : out   std_logic;
    m_ready : in    std_logic
  );
end entity packet_sum;

architecture rtl of packet_sum is

  signal acc      : signed(23 downto 0); -- the total so far
  signal next_acc : signed(23 downto 0);
  signal take     : std_logic;

begin

  s_ready  <= not m_valid or m_ready;
  take     <= s_valid and s_ready;
  next_acc <= acc + resize(s_data, 24);

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        acc     <= (others => '0');
        m_sum   <= (others => '0');
        m_valid <= '0';
      else
        if m_ready = '1' then
          m_valid <= '0';
        end if;
        if take = '1' and s_last = '1' then
          m_sum   <= next_acc;
          m_valid <= '1';
          acc     <= (others => '0');
        elsif take = '1' then
          acc <= next_acc;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
