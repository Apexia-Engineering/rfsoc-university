-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- delay_line: hold a stream back by DELAY clocks, so it lines up with a slower path beside it.
-- RFSoC University, F7 module 4.
--
-- Your turn: move data and valid along by one place on every clock. Reset the part that has to be
-- reset and nothing else: a LUT used as a shift register has no reset input, so one reset too many
-- turns 32 LUTs into 640 flip-flops.
--
--   q(n + DELAY) = d(n) and out_valid(n + DELAY) = in_valid(n)
--   After rst, out_valid stays low until something valid has passed all the way through.
--   q is only meaningful while out_valid is high, so the data needs no reset.

library ieee;
use ieee.std_logic_1164.all;

entity delay_line is
  generic (
    WIDTH : positive := 32;
    DELAY : positive := 20
  );
  port (
    clk       : in    std_logic;
    rst       : in    std_logic; -- synchronous
    in_valid  : in    std_logic;
    d         : in    std_logic_vector(WIDTH - 1 downto 0);
    out_valid : out   std_logic;
    q         : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity delay_line;

architecture rtl of delay_line is

  type pipe_t is array(1 to DELAY) of std_logic_vector(WIDTH - 1 downto 0);

  signal data  : pipe_t;
  signal valid : std_logic_vector(1 to DELAY);

begin

  process (clk)
  begin

    if rising_edge(clk) then
      -- your turn
      data(1)  <= d;
      valid(1) <= in_valid;
    end if;

  end process;

  q         <= data(DELAY);
  out_valid <= valid(DELAY);

end architecture rtl;
