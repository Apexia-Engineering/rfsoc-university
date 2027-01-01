-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- iq_packetizer: cuts one packet out of an endless stream of samples for an AXI DMA.
-- The same circuit as iq_packetizer.v, which explains the control and status words.
-- The tests in tests/ run on both files.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity iq_packetizer is
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    control       : in    std_logic_vector(31 downto 0);
    status        : out   std_logic_vector(31 downto 0);
    s_axis_tdata  : in    std_logic_vector(31 downto 0);
    s_axis_tvalid : in    std_logic;
    s_axis_tready : out   std_logic;
    m_axis_tdata  : out   std_logic_vector(127 downto 0);
    m_axis_tkeep  : out   std_logic_vector(15 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tlast  : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity iq_packetizer;

architecture rtl of iq_packetizer is

  signal start_sync : std_logic_vector(1 downto 0);
  signal start_seen : std_logic;
  signal start      : std_logic;

  signal filling : std_logic;                     -- samples of this packet are still being collected
  signal phase   : unsigned(1 downto 0);          -- which quarter of the beat comes next
  signal partial : std_logic_vector(95 downto 0); -- the first three samples of the beat
  signal left    : unsigned(23 downto 0);         -- beats still to hand to the output register
  signal sent    : unsigned(23 downto 0);         -- beats the DMA side has taken
  signal started : std_logic;
  signal lost    : std_logic;
  signal gap     : std_logic;
  signal valid   : std_logic;

  attribute async_reg               : string;
  attribute async_reg of start_sync : signal is "TRUE";

begin

  start         <= start_sync(1) xor start_seen;
  s_axis_tready <= '1';
  m_axis_tkeep  <= (others => '1');
  m_axis_tvalid <= valid;
  status        <= (filling or valid) & lost & gap & start_seen & "0000" & std_logic_vector(sent);

  packet : process (aclk)
  begin

    if rising_edge(aclk) then
      start_sync <= start_sync(0) & control(31);
      start_seen <= start_sync(1);

      if valid = '1' and m_axis_tready = '1' then
        valid        <= '0';
        m_axis_tlast <= '0';
        sent         <= sent + 1;
      end if;

      if filling = '1' then
        if s_axis_tvalid = '1' then
          started <= '1';
          phase   <= phase + 1;

          case phase is

            when "00" =>

              partial(31 downto 0) <= s_axis_tdata;

            when "01" =>

              partial(63 downto 32) <= s_axis_tdata;

            when "10" =>

              partial(95 downto 64) <= s_axis_tdata;

            when others =>

              if valid = '0' or m_axis_tready = '1' then
                m_axis_tdata <= s_axis_tdata & partial;
                valid        <= '1';
                left         <= left - 1;
                if left = 1 then
                  m_axis_tlast <= '1';
                  filling      <= '0';
                end if;
              else
                lost <= '1';
              end if;

          end case;

        elsif started = '1' then
          gap <= '1';
        end if;
      elsif start = '1' and valid = '0' and unsigned(control(23 downto 0)) /= 0 then
        filling <= '1';
        phase   <= "00";
        left    <= unsigned(control(23 downto 0));
        sent    <= (others => '0');
        started <= '0';
        lost    <= '0';
        gap     <= '0';
      end if;

      if aresetn = '0' then
        start_seen   <= start_sync(1);
        filling      <= '0';
        valid        <= '0';
        m_axis_tlast <= '0';
        phase        <= "00";
        left         <= (others => '0');
        sent         <= (others => '0');
        started      <= '0';
        lost         <= '0';
        gap          <= '0';
      end if;
    end if;

  end process packet;

end architecture rtl;
