-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- meta_ff: a flip-flop whose simulation misbehaves the way hardware can.
-- RFSoC University, F6 module 9. Given.
--
-- When d changes within WINDOW_PS of a clock edge, each bit independently
-- settles to its old or its new value, chosen at random. Real hardware does
-- this over a window far narrower than a picosecond; widen it here so that a
-- bug which takes a month to appear in the lab appears in a second.
--
-- WINDOW_PS = 0 gives an ordinary flip-flop, which is what synthesis builds.
-- Limits of the model: it picks a value, it does not stay undecided. Module 9
-- explains what the synchronizer's second flip-flop is for.

library ieee;
use ieee.std_logic_1164.all;
use ieee.math_real.all;

entity meta_ff is
  generic (
    WIDTH     : positive := 1;
    WINDOW_PS : natural  := 0;
    SEED      : positive := 1
  );
  port (
    clk : in    std_logic;
    d   : in    std_logic_vector(WIDTH - 1 downto 0);
    q   : out   std_logic_vector(WIDTH - 1 downto 0)
  );
end entity meta_ff;

architecture rtl of meta_ff is

  signal q_r : std_logic_vector(WIDTH - 1 downto 0) := (others => '0');

begin

  q <= q_r;

  gen_plain : if WINDOW_PS = 0 generate

    process (clk)
    begin

      if rising_edge(clk) then
        q_r <= d;
      end if;

    end process;

  end generate gen_plain;

  -- Only built when a test asks for it. Synthesis leaves WINDOW_PS at 0.

  gen_inject : if WINDOW_PS > 0 generate

    gen_bit : for i in 0 to WIDTH - 1 generate

      process

        constant WINDOW  : time     := WINDOW_PS * 1 ps;
        variable s1      : positive := SEED * 7919 + i;
        variable s2      : positive := SEED + i * 104729 + 1;
        variable r       : real;
        variable at_edge : std_logic;

      begin

        wait until rising_edge(clk);
        at_edge := d(i);
        wait for WINDOW;

        if d(i)'last_event <= 2 * WINDOW then
          uniform(s1, s2, r);
          if r < 0.5 then
            q_r(i) <= d(i);
          else
            q_r(i) <= d(i)'last_value;
          end if;
        else
          q_r(i) <= at_edge;
        end if;

      end process;

    end generate gen_bit;

  end generate gen_inject;

end architecture rtl;
