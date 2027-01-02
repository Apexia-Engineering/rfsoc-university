-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ram_sdp: a simple dual-port RAM. One port writes, the other reads, both on clk.
-- RFSoC University, F7 module 3 (reference answer).
--
--   write   on a clock edge with we = '1', mem(waddr) becomes wdata
--   read    rdata is mem(raddr) as it was before the edge, two clocks later
--           (one clock for the RAM, one for its output register)
--   Nothing resets the contents. They start at zero, which block RAM can do from the bitstream.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ram_sdp is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 10
  );
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous: clears rdata only
    we    : in    std_logic;
    waddr : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    wdata : in    std_logic_vector(WIDTH - 1 downto 0);
    raddr : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    rdata : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity ram_sdp;

architecture rtl of ram_sdp is

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem     : mem_t := (others => (others => '0'));
  signal ram_out : std_logic_vector(WIDTH - 1 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if we = '1' then
        mem(to_integer(unsigned(waddr))) <= wdata;
      end if;
      ram_out <= mem(to_integer(unsigned(raddr))); -- the RAM's own read, one clock

      if rst = '1' then                            -- the output register: one more clock,
        rdata <= (others => '0');                  -- and the only thing rst touches
      else
        rdata <= ram_out;
      end if;
    end if;

  end process;

end architecture rtl;
