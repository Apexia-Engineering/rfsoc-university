-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- bus_gray: a counter crosses to another clock in Gray code.
-- RFSoC University, F6 module 9. Your job: two lines, marked below.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity bus_gray is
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
end entity bus_gray;

architecture rtl of bus_gray is

  signal count      : unsigned(WIDTH - 1 downto 0) := (others => '0');
  signal count_next : unsigned(WIDTH - 1 downto 0);
  signal gray       : unsigned(WIDTH - 1 downto 0) := (others => '0'); -- registered: this is what crosses
  signal gray_dst   : std_logic_vector(WIDTH - 1 downto 0);

begin

  count_next <= count + 1;

  process (src_clk)
  begin

    if rising_edge(src_clk) then
      count <= count_next;
      gray  <= count_next; -- 1. Gray-code it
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
      d   => std_logic_vector(gray),
      q   => gray_dst
    );

  -- Gray to binary: each bit is the XOR of all Gray bits at or above it.
  process (all)

    variable b : std_logic_vector(WIDTH - 1 downto 0);

  begin

    b(WIDTH - 1) := gray_dst(WIDTH - 1);

    for i in WIDTH - 2 downto 0 loop

      b(i) := gray_dst(i); -- 2. decode it

    end loop;

    dst_count <= b;

  end process;

end architecture rtl;
