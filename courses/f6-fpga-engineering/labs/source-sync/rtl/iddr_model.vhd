-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- iddr_model: what an input DDR register does, for free simulators.
-- RFSoC University, F6 module 12. Given.
--
-- One bit is taken on each edge of c. Both come out together after the next rising
-- edge: q1 is the bit taken on the rising edge, q2 the one taken on the falling edge
-- after it. That is IDDRE1's SAME_EDGE_PIPELINED mode. The real primitive adds
-- more cycles of delay; simulate with AMD's own model before you count on a latency.

library ieee;
use ieee.std_logic_1164.all;

entity iddr_model is
  generic (
    WINDOW_PS : natural := 0 -- random capture this close to an edge, see meta_ff
  );
  port (
    c  : in    std_logic;
    d  : in    std_logic;
    q1 : out   std_logic;
    q2 : out   std_logic
  );
end entity iddr_model;

architecture rtl of iddr_model is

  signal c_n  : std_logic;
  signal d_v  : std_logic_vector(0 downto 0);
  signal rise : std_logic_vector(0 downto 0);
  signal fall : std_logic_vector(0 downto 0);
  signal q1_r : std_logic := '0';
  signal q2_r : std_logic := '0';

begin

  c_n    <= not c;
  d_v(0) <= d;
  q1     <= q1_r;
  q2     <= q2_r;

  on_rise : entity work.meta_ff
    generic map (
      WINDOW_PS => WINDOW_PS,
      SEED      => 21
    )
    port map (
      clk => c,
      d   => d_v,
      q   => rise
    );

  on_fall : entity work.meta_ff
    generic map (
      WINDOW_PS => WINDOW_PS,
      SEED      => 22
    )
    port map (
      clk => c_n,
      d   => d_v,
      q   => fall
    );

  process (c)
  begin

    if rising_edge(c) then
      q1_r <= rise(0);
      q2_r <= fall(0);
    end if;

  end process;

end architecture rtl;
