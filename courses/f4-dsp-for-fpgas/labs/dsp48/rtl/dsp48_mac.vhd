-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- dsp48_mac: p = RND + sum of (a + d) * b, from the sample marked first to the
-- one marked last. RFSoC University, F4 module 2.
--
-- The arithmetic is right and every width is right, but the answers are wrong:
-- two paths are not as long as the path they meet. Draw the pipeline, count the
-- registers on each path, and add what is missing. a, d, b, first and last all
-- enter in the same clock, and p must be ready four clocks later.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity dsp48_mac is
  generic (
    RND : integer := 0 -- added once per sum: a rounding constant
  );
  port (
    clk   : in    std_logic;
    a     : in    signed(26 downto 0);
    d     : in    signed(26 downto 0);
    b     : in    signed(17 downto 0);
    first : in    std_logic;
    last  : in    std_logic;
    p     : out   signed(47 downto 0);
    done  : out   std_logic -- p holds a finished sum
  );
end entity dsp48_mac;

architecture rtl of dsp48_mac is

  signal a1      : signed(26 downto 0);
  signal d1      : signed(26 downto 0);
  signal ad      : signed(26 downto 0);
  signal b1      : signed(17 downto 0);
  signal m       : signed(44 downto 0);
  signal first_q : std_logic_vector(1 downto 0) := (others => '0');
  signal last_q  : std_logic_vector(3 downto 0) := (others => '0');

begin

  process (clk)
  begin

    if rising_edge(clk) then
      a1      <= a;                              -- AREG = 1
      d1      <= d;                              -- DREG = 1
      ad      <= a1 + d1;                        -- ADREG = 1: 27 bits, and it wraps
      b1      <= b;
      m       <= ad * b1;                        -- MREG = 1
      first_q <= first_q(0) & first;
      last_q  <= last_q(2 downto 0) & last;
      if first_q(1) = '1' then                   -- PREG = 1
        p <= resize(m, 48) + to_signed(RND, 48);
      else
        p <= resize(m, 48) + p;
      end if;
    end if;

  end process;

  done <= last_q(3);

end architecture rtl;
