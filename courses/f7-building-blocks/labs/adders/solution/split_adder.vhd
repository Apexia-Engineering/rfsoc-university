-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- split_adder: a WIDTH-bit adder cut in two, so each clock period holds only half the carry chain.
-- RFSoC University, F7 module 2 (reference answer).
--
--   s(n + 2) = a(n) + b(n), with the carry out in s(WIDTH). out_valid is in_valid two clocks later.
--   WIDTH must be even.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity split_adder is
  generic (
    WIDTH : positive := 64
  );
  port (
    clk       : in    std_logic;
    in_valid  : in    std_logic;
    a         : in    std_logic_vector(WIDTH - 1 downto 0);
    b         : in    std_logic_vector(WIDTH - 1 downto 0);
    out_valid : out   std_logic;
    s         : out   std_logic_vector(WIDTH downto 0)
  );
end entity split_adder;

architecture rtl of split_adder is

  constant HALF : positive := WIDTH / 2;

  signal lo1 : unsigned(HALF downto 0);     -- low half of the sum, with its carry on top
  signal a1  : unsigned(HALF - 1 downto 0); -- high halves, waiting for that carry
  signal b1  : unsigned(HALF - 1 downto 0);
  signal v1  : std_logic := '0';

begin

  process (clk)
  begin

    if rising_edge(clk) then
      -- stage 1: add the low halves
      lo1 <= resize(unsigned(a(HALF - 1 downto 0)), HALF + 1) + unsigned(b(HALF - 1 downto 0));
      a1  <= unsigned(a(WIDTH - 1 downto HALF));
      b1  <= unsigned(b(WIDTH - 1 downto HALF));
      v1  <= in_valid;

      -- stage 2: add the high halves and the carry; the low half only waits
      s(HALF - 1 downto 0) <= std_logic_vector(lo1(HALF - 1 downto 0));
      s(WIDTH downto HALF) <= std_logic_vector(resize(a1, HALF + 1) + b1 + lo1(HALF downto HALF));
      out_valid            <= v1;
    end if;

  end process;

end architecture rtl;
