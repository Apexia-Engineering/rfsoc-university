-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fifo_sync: a queue of 2 ** ADDR_WIDTH words on one clock, first word falls through.
-- RFSoC University, F7 module 7.
--
-- Your turn: work out used, full and empty from the two pointers. As it stands the queue says it
-- is never full and never empty, so it overwrites words nobody has read and repeats old ones.
--
--   write   din goes in on a clock edge with wr_en = '1' and full = '0'
--   read    dout shows the oldest word whenever empty = '0'; an edge with rd_en = '1' drops it
--   A write while full and a read while empty are ignored. level is how many words are inside.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fifo_sync is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 5
  );
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous: empties the queue
    wr_en : in    std_logic;
    din   : in    std_logic_vector(WIDTH - 1 downto 0);
    full  : out   std_logic;
    rd_en : in    std_logic;
    dout  : out   std_logic_vector(WIDTH - 1 downto 0);
    empty : out   std_logic;
    level : out   std_logic_vector(ADDR_WIDTH downto 0)
  );
end entity fifo_sync;

architecture rtl of fifo_sync is

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem : mem_t;

  -- The pointers count every word ever written and read. The bottom ADDR_WIDTH bits are the
  -- address; the extra top bit tells a full queue from an empty one.
  signal wptr : unsigned(ADDR_WIDTH downto 0) := (others => '0');
  signal rptr : unsigned(ADDR_WIDTH downto 0) := (others => '0');
  signal used : unsigned(ADDR_WIDTH downto 0);

  signal full_i  : std_logic;
  signal empty_i : std_logic;

begin

  -- your turn
  used    <= (others => '0');
  full_i  <= '0';
  empty_i <= '0';

  process (clk)
  begin

    if rising_edge(clk) then
      if wr_en = '1' and full_i = '0' then
        mem(to_integer(wptr(ADDR_WIDTH - 1 downto 0))) <= din;
        wptr                                           <= wptr + 1;
      end if;
      if rd_en = '1' and empty_i = '0' then
        rptr <= rptr + 1;
      end if;
      if rst = '1' then
        wptr <= (others => '0');
        rptr <= (others => '0');
      end if;
    end if;

  end process;

  dout  <= mem(to_integer(rptr(ADDR_WIDTH - 1 downto 0)));
  full  <= full_i;
  empty <= empty_i;
  level <= std_logic_vector(used);

end architecture rtl;
