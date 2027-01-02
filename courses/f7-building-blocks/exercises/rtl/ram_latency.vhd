-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- ram_latency: a four-word block-RAM style memory with its output register, loaded with 10 to 13.
-- RFSoC University, F7 module 3. tools/check_waves.py simulates this file to prove the answer to
-- the ram-latency timing puzzle.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity ram_latency is
  port (
    clk     : in    std_logic;
    we      : in    std_logic;
    waddr   : in    std_logic_vector(1 downto 0);
    wdata   : in    std_logic_vector(6 downto 0);
    raddr   : in    std_logic_vector(1 downto 0);
    ram_out : out   std_logic_vector(6 downto 0); -- one clock after raddr
    rdata   : out   std_logic_vector(6 downto 0)  -- two clocks after raddr
  );
end entity ram_latency;

architecture rtl of ram_latency is

  type mem_t is array(0 to 3) of unsigned(6 downto 0);

  signal mem   : mem_t := (to_unsigned(10, 7), to_unsigned(11, 7), to_unsigned(12, 7), to_unsigned(13, 7));
  signal first : unsigned(6 downto 0);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if we = '1' then
        mem(to_integer(unsigned(waddr))) <= unsigned(wdata);
      end if;
      first <= mem(to_integer(unsigned(raddr)));
      rdata <= std_logic_vector(first);
    end if;

  end process;

  ram_out <= std_logic_vector(first);

end architecture rtl;
