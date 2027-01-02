-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A small RAM with an asynchronous read: the code that asks for distributed RAM.
-- RFSoC University, F7 module 4, for `make report`.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity small_ram is
  generic (
    WIDTH      : positive := 32;
    ADDR_WIDTH : positive := 5
  );
  port (
    clk   : in    std_logic;
    we    : in    std_logic;
    waddr : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    wdata : in    std_logic_vector(WIDTH - 1 downto 0);
    raddr : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    rdata : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity small_ram;

architecture rtl of small_ram is

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(WIDTH - 1 downto 0);

  signal mem : mem_t;

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if we = '1' then
        mem(to_integer(unsigned(waddr))) <= wdata;
      end if;
    end if;

  end process;

  rdata <= mem(to_integer(unsigned(raddr)));

end architecture rtl;
