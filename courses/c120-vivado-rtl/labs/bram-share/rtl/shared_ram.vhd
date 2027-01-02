-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Two buffers of 1,024 32-bit words between the processor and the logic. Each has one writer.
--   IN    the processor writes it (and can read it back), the logic reads it
--   OUT   the logic writes it, the processor reads it
--
-- The processor's port connects to an AXI BRAM controller. Its address counts BYTES:
--   bits 1 to 0 pick a byte, bits 11 to 2 a word, bit 12 picks the buffer (0 is IN, 1 is OUT).
--   It reads with a latency of one clock, which is what the controller expects.
-- The logic's addresses count WORDS, and its reads take two clocks: the RAM and its output register.

library ieee;
  use ieee.std_logic_1164.all;
  use ieee.numeric_std.all;

entity shared_ram is
  port (
    clk      : in    std_logic;
    ps_en    : in    std_logic;
    ps_we    : in    std_logic_vector(3 downto 0);
    ps_addr  : in    std_logic_vector(12 downto 0);
    ps_wdata : in    std_logic_vector(31 downto 0);
    ps_rdata : out   std_logic_vector(31 downto 0);
    rd_addr  : in    unsigned(9 downto 0);
    rd_data  : out   std_logic_vector(31 downto 0);
    wr_en    : in    std_logic;
    wr_addr  : in    unsigned(9 downto 0);
    wr_data  : in    std_logic_vector(31 downto 0)
  );
end entity shared_ram;

architecture rtl of shared_ram is

  type mem_t is array(0 to 1023) of std_logic_vector(31 downto 0);

  signal mem_in  : mem_t := (others => (others => '0'));
  signal mem_out : mem_t := (others => (others => '0'));

  signal ps_word   : natural range 0 to 1023;
  signal ps_in     : std_logic_vector(31 downto 0) := (others => '0');
  signal ps_out    : std_logic_vector(31 downto 0) := (others => '0');
  signal ps_is_out : std_logic                     := '0';
  signal rd_ram    : std_logic_vector(31 downto 0) := (others => '0');

begin

  ps_word <= to_integer(unsigned(ps_addr(11 downto 2)));

  buffer_in : process (clk)
  begin

    if rising_edge(clk) then
      if ps_en = '1' then

        for b in 0 to 3 loop

          if ps_we(b) = '1' and ps_addr(12) = '0' then
            mem_in(ps_word)(8 * b + 7 downto 8 * b) <= ps_wdata(8 * b + 7 downto 8 * b);
          end if;

        end loop;

        ps_in <= mem_in(ps_word);
      end if;
      rd_ram  <= mem_in(to_integer(rd_addr));
      rd_data <= rd_ram;
    end if;

  end process buffer_in;

  buffer_out : process (clk)
  begin

    if rising_edge(clk) then
      if wr_en = '1' then
        mem_out(to_integer(wr_addr)) <= wr_data;
      end if;
      if ps_en = '1' then
        ps_out    <= mem_out(ps_word);
        ps_is_out <= ps_addr(12);
      end if;
    end if;

  end process buffer_out;

  ps_rdata <= ps_out when ps_is_out = '1' else
              ps_in;

end architecture rtl;
