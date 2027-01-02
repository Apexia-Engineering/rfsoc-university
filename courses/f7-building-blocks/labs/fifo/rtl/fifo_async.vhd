-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fifo_async: a queue of 2 ** ADDR_WIDTH words between two unrelated clocks, first word falls through.
-- RFSoC University, F7 module 7. Given: read it beside the lesson.
--
-- Each side needs to see the other side's pointer. A binary pointer can change many bits at once, and
-- a synchronizer that catches it in the middle of a change can return a value that never existed. In
-- Gray code one bit changes per step, so the worst case is a pointer that is one step old. An old
-- pointer makes the queue look fuller to the writer and emptier to the reader than it is: both safe.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fifo_async is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 5
  );
  port (
    wr_clk : in    std_logic;
    wr_en  : in    std_logic;
    din    : in    std_logic_vector(WIDTH - 1 downto 0);
    full   : out   std_logic;
    rd_clk : in    std_logic;
    rd_en  : in    std_logic;
    dout   : out   std_logic_vector(WIDTH - 1 downto 0);
    empty  : out   std_logic
  );
end entity fifo_async;

architecture rtl of fifo_async is

  subtype ptr_t is unsigned(ADDR_WIDTH downto 0);

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  function to_gray (
    b : ptr_t
  ) return ptr_t is
  begin

    return b xor shift_right(b, 1);

  end function to_gray;

  signal mem : mem_t;

  signal wbin,      wgray     : ptr_t := (others => '0'); -- write pointer, on wr_clk
  signal rbin,      rgray     : ptr_t := (others => '0'); -- read pointer, on rd_clk
  signal rgray_w1,  rgray_w2  : ptr_t := (others => '0'); -- rgray seen by wr_clk
  signal wgray_r1,  wgray_r2  : ptr_t := (others => '0'); -- wgray seen by rd_clk
  signal wbin_next, rbin_next : ptr_t;
  signal rgray_lap            : ptr_t;

  signal full_i,    empty_i : std_logic;

  attribute async_reg : string;
  attribute async_reg of rgray_w1, rgray_w2, wgray_r1, wgray_r2 : signal is "true";

begin

  -- write side
  wbin_next <= wbin + 1 when wr_en = '1' and full_i = '0' else
               wbin;

  write_side : process (wr_clk)
  begin

    if rising_edge(wr_clk) then
      if wr_en = '1' and full_i = '0' then
        mem(to_integer(wbin(ADDR_WIDTH - 1 downto 0))) <= din;
      end if;
      wbin     <= wbin_next;
      wgray    <= to_gray(wbin_next);
      rgray_w1 <= rgray;
      rgray_w2 <= rgray_w1;
    end if;

  end process write_side;

  -- Full when the write pointer is a whole lap ahead. In Gray code that is: top two bits differ.
  rgray_lap <= not rgray_w2(ADDR_WIDTH downto ADDR_WIDTH - 1) & rgray_w2(ADDR_WIDTH - 2 downto 0);
  full_i    <= '1' when wgray = rgray_lap else
               '0';

  -- read side
  rbin_next <= rbin + 1 when rd_en = '1' and empty_i = '0' else
               rbin;

  read_side : process (rd_clk)
  begin

    if rising_edge(rd_clk) then
      rbin     <= rbin_next;
      rgray    <= to_gray(rbin_next);
      wgray_r1 <= wgray;
      wgray_r2 <= wgray_r1;
    end if;

  end process read_side;

  empty_i <= '1' when rgray = wgray_r2 else
             '0';
  dout    <= mem(to_integer(rbin(ADDR_WIDTH - 1 downto 0)));

  full  <= full_i;
  empty <= empty_i;

end architecture rtl;
