-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- bus_binary: a counter crosses to another clock as a plain binary bus.
-- RFSoC University, F6 module 9. Given, and wrong on purpose.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity bus_binary is
  generic (
    WIDTH     : positive := 8;
    WINDOW_PS : natural  := 0
  );
  port (
    src_clk   : in    std_logic;
    dst_clk   : in    std_logic;
    src_count : out   std_logic_vector(WIDTH - 1 downto 0);
    dst_count : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity bus_binary;

architecture rtl of bus_binary is

  signal count : unsigned(WIDTH - 1 downto 0) := (others => '0');

begin

  process (src_clk)
  begin

    if rising_edge(src_clk) then
      count <= count + 1;
    end if;

  end process;

  src_count <= std_logic_vector(count);

  sync : entity work.sync_bits
    generic map (
      WIDTH     => WIDTH,
      WINDOW_PS => WINDOW_PS
    )
    port map (
      clk => dst_clk,
      d   => std_logic_vector(count),
      q   => dst_count
    );

end architecture rtl;
