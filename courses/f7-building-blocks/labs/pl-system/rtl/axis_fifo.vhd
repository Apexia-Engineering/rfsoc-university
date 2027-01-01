-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A small stream FIFO for a source that cannot wait. When it is full, the beat is
-- dropped, and `dropped` is high for one clock to say so.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity axis_fifo is
  generic (
    WIDTH      : positive := 64;
    DEPTH_LOG2 : positive := 6
  );
  port (
    aclk          : in    std_logic;
    aresetn       : in    std_logic;
    s_axis_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_axis_tvalid : in    std_logic;
    dropped       : out   std_logic;
    m_axis_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_axis_tvalid : out   std_logic;
    m_axis_tready : in    std_logic
  );
end entity axis_fifo;

architecture rtl of axis_fifo is

  type mem_t is array(0 to 2 ** DEPTH_LOG2 - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem   : mem_t;
  signal wr    : unsigned(DEPTH_LOG2 - 1 downto 0);
  signal rd    : unsigned(DEPTH_LOG2 - 1 downto 0);
  signal count : natural range 0 to 2 ** DEPTH_LOG2;
  signal full  : std_logic;
  signal push  : std_logic;
  signal pop   : std_logic;

begin

  full          <= '1' when count = 2 ** DEPTH_LOG2 else
                   '0';
  push          <= s_axis_tvalid and not full;
  pop           <= m_axis_tvalid and m_axis_tready;
  m_axis_tvalid <= '1' when count /= 0 else
                   '0';
  m_axis_tdata  <= mem(to_integer(rd));

  fifo : process (aclk)
  begin

    if rising_edge(aclk) then
      if push = '1' then
        mem(to_integer(wr)) <= s_axis_tdata;
      end if;
      if aresetn = '0' then
        wr      <= (others => '0');
        rd      <= (others => '0');
        count   <= 0;
        dropped <= '0';
      else
        if push = '1' then
          wr <= wr + 1;
        end if;
        if pop = '1' then
          rd <= rd + 1;
        end if;
        if push = '1' and pop = '0' then
          count <= count + 1;
        elsif push = '0' and pop = '1' then
          count <= count - 1;
        end if;
        dropped <= s_axis_tvalid and full;
      end if;
    end if;

  end process fifo;

end architecture rtl;
