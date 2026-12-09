-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- beat_counter: counts AXI4-Stream transfers seen on a channel.
-- RFSoC University, F7 module 8. tools/check_waves.py simulates this file to
-- prove the answer to the axis-beats timing puzzle.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity beat_counter is
  generic (
    WIDTH : positive := 4
  );
  port (
    clk    : in    std_logic;
    rst    : in    std_logic;  -- synchronous, active high
    tvalid : in    std_logic;
    tready : in    std_logic;
    beats  : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity beat_counter;

architecture rtl of beat_counter is

  signal n : unsigned(WIDTH - 1 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        n <= (others => '0');
      elsif tvalid = '1' and tready = '1' then  -- a transfer happens on this edge
        n <= n + 1;
      end if;
    end if;

  end process;

  beats <= std_logic_vector(n);

end architecture rtl;
