-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- axis_fifo: a queue of DEPTH beats between two AXI4-Streams. RFSoC University, F3 module 8.
--
--   1. Beats come out in the order they went in, each with its own tlast. None is lost or repeated.
--   2. It holds exactly DEPTH beats: with the output stalled, it takes DEPTH beats and then
--      s_tready goes low.
--   3. level is the number of beats inside.
--   4. Both sides follow the AXI4-Stream rules.
--   5. With nobody waiting, a beat goes in and a beat comes out on every clock.
--   6. A reset empties it, at any time.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use ieee.math_real.all;

entity axis_fifo is
  generic (
    DEPTH : positive := 16; -- a power of two
    WIDTH : positive := 16
  );
  port (
    clk      : in    std_logic;
    rst      : in    std_logic; -- synchronous, active high
    s_tdata  : in    std_logic_vector(WIDTH - 1 downto 0);
    s_tlast  : in    std_logic;
    s_tvalid : in    std_logic;
    s_tready : out   std_logic;
    m_tdata  : out   std_logic_vector(WIDTH - 1 downto 0);
    m_tlast  : out   std_logic;
    m_tvalid : out   std_logic;
    m_tready : in    std_logic;
    level    : out   unsigned(integer(ceil(log2(real(DEPTH)))) downto 0)
  );
end entity axis_fifo;

architecture rtl of axis_fifo is

  constant AW : positive := integer(ceil(log2(real(DEPTH))));

  type mem_t is array(0 to DEPTH - 1) of std_logic_vector(WIDTH downto 0);

  signal mem : mem_t;                     -- tlast & tdata
  signal wp  : unsigned(AW - 1 downto 0); -- where the next beat goes
  signal rp  : unsigned(AW - 1 downto 0); -- where the oldest one is
  signal put : std_logic;
  signal get : std_logic;

begin

  s_tready <= '1' when level /= DEPTH else
              '0';
  m_tvalid <= '1' when level /= 0 else
              '0';

  put <= s_tvalid and s_tready;
  get <= m_tvalid and m_tready;

  (m_tlast, m_tdata) <= mem(to_integer(rp));

  process (clk)
  begin

    if rising_edge(clk) then
      if put = '1' then
        mem(to_integer(wp)) <= s_tlast & s_tdata;
      end if;
      if rst = '1' then
        wp    <= (others => '0');
        rp    <= (others => '0');
        level <= (others => '0');
      else
        if put = '1' then
          wp <= wp + 1;
        end if;
        if get = '1' then
          rp <= rp + 1;
        end if;
        if put = '1' and get = '0' then
          level <= level + 1;
        elsif get = '1' and put = '0' then
          level <= level - 1;
        end if;
      end if;
    end if;

  end process;

end architecture rtl;
