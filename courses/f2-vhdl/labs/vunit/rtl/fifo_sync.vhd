-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fifo_sync: a first-in, first-out buffer with one clock.
-- RFSoC University, F2 module 16. Given: this is the design under test.
--
--   wr = '1' and not full   din is stored at the back
--   rd = '1' and not empty  the front word leaves; dout shows the next one
--   dout always shows the front word while not empty (first-word fall-through)
--   a write when full, or a read when empty, is ignored

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fifo_sync is
  generic (
    WIDTH : positive := 8;
    DEPTH : positive := 16
  );
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous, active high: empties the FIFO
    wr    : in    std_logic;
    din   : in    std_logic_vector(WIDTH - 1 downto 0);
    rd    : in    std_logic;
    dout  : out   std_logic_vector(WIDTH - 1 downto 0);
    full  : out   std_logic;
    empty : out   std_logic
  );
end entity fifo_sync;

architecture rtl of fifo_sync is

  type mem_t is array(0 to DEPTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem   : mem_t;
  signal head  : natural range 0 to DEPTH - 1; -- next word to read
  signal tail  : natural range 0 to DEPTH - 1; -- next free slot
  signal count : natural range 0 to DEPTH;

  function next_index (
    i : natural
  ) return natural is
  begin

    if i = DEPTH - 1 then
      return 0;
    else
      return i + 1;
    end if;

  end function next_index;

begin

  process (clk)

    variable do_wr : boolean;
    variable do_rd : boolean;

  begin

    if rising_edge(clk) then
      if rst = '1' then
        head  <= 0;
        tail  <= 0;
        count <= 0;
      else
        do_wr := wr = '1' and count < DEPTH;
        do_rd := rd = '1' and count > 0;

        if do_wr then
          mem(tail) <= din;
          tail      <= next_index(tail);
        end if;

        if do_rd then
          head <= next_index(head);
        end if;

        if do_wr and not do_rd then
          count <= count + 1;
        elsif do_rd and not do_wr then
          count <= count - 1;
        end if;
      end if;
    end if;

  end process;

  dout  <= mem(head);
  full  <= '1' when count = DEPTH else
           '0';
  empty <= '1' when count = 0 else
           '0';

end architecture rtl;
