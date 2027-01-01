-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- waveform_ram: 2^ADDR_WIDTH words of 32 bits with two clocks.
-- RFSoC University, 120 module 12. Given.
--
--   port A   the processor, through AMD's AXI BRAM Controller: byte addresses, byte enables,
--            read data one clock after the address
--   port B   the player: word addresses, read only, data two clocks after the address,
--            because the block RAM's output register is in use

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity waveform_ram is
  generic (
    ADDR_WIDTH : positive := 14
  );
  port (
    a_clk  : in    std_logic;
    a_rst  : in    std_logic; -- part of the BRAM interface, not used
    a_en   : in    std_logic;
    a_we   : in    std_logic_vector(3 downto 0);
    a_addr : in    std_logic_vector(ADDR_WIDTH + 1 downto 0);
    a_din  : in    std_logic_vector(31 downto 0);
    a_dout : out   std_logic_vector(31 downto 0);
    b_clk  : in    std_logic;
    b_en   : in    std_logic;
    b_addr : in    std_logic_vector(ADDR_WIDTH - 1 downto 0);
    b_data : out   std_logic_vector(31 downto 0)
  );
end entity waveform_ram;

architecture rtl of waveform_ram is

  type mem_t is array(0 to 2 ** ADDR_WIDTH - 1) of std_logic_vector(31 downto 0);

  signal mem    : mem_t := (others => (others => '0')); -- only port A writes, so a signal will do
  signal b_word : std_logic_vector(31 downto 0);

  attribute ram_style : string;
  attribute ram_style of mem : signal is "block";

begin

  port_a : process (a_clk)

    variable word : natural range 0 to 2 ** ADDR_WIDTH - 1;

  begin

    if rising_edge(a_clk) then
      if a_en = '1' then
        word   := to_integer(unsigned(a_addr(ADDR_WIDTH + 1 downto 2)));
        a_dout <= mem(word);

        for k in 0 to 3 loop

          if a_we(k) = '1' then
            mem(word)(8 * k + 7 downto 8 * k) <= a_din(8 * k + 7 downto 8 * k);
          end if;

        end loop;

      end if;
    end if;

  end process port_a;

  port_b : process (b_clk)
  begin

    if rising_edge(b_clk) then
      if b_en = '1' then
        b_word <= mem(to_integer(unsigned(b_addr)));
      end if;
      b_data <= b_word;
    end if;

  end process port_b;

end architecture rtl;
