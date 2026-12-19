-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- seq_detect: a Moore machine that raises found for one cycle after the
-- serial input din has carried 1, 0, 1, 1. Matches may overlap, so
-- 1011011 contains two.
-- RFSoC University, F2 module 9.
--
-- Your turn. The state type, the state register and got_none are done.
--   1. Fill in the four TODO branches of next_state_logic. In each state ask:
--      after this din, how much of 1011 have I seen? Matches overlap, so
--      after 1011 a following 0 already gives you 10.
--   2. Drive found from the state, so it is '1' only in got_1011.

library ieee;
use ieee.std_logic_1164.all;

entity seq_detect is
  port (
    clk   : in    std_logic;
    rst   : in    std_logic; -- synchronous, active high
    din   : in    std_logic; -- one bit per clock
    found : out   std_logic  -- '1' in the cycle after the last bit of 1011
  );
end entity seq_detect;

architecture rtl of seq_detect is

  -- Each state names the part of 1011 seen so far.

  type state_t is (got_none, got_1, got_10, got_101, got_1011);

  signal state      : state_t;
  signal next_state : state_t;

begin

  -- The state register: the only clocked process.
  state_reg : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        state <= got_none;
      else
        state <= next_state;
      end if;
    end if;

  end process state_reg;

  -- Next-state logic: combinational, so every path assigns next_state.
  next_state_logic : process (all)
  begin

    case state is

      when got_none =>

        next_state <= got_1 when din = '1' else got_none;

      when got_1 =>

        next_state <= got_none;                           -- TODO

      when got_10 =>

        next_state <= got_none;                           -- TODO

      when got_101 =>

        next_state <= got_none;                           -- TODO

      when got_1011 =>

        next_state <= got_none;                           -- TODO

    end case;

  end process next_state_logic;

  -- Moore output: depends on the state alone.
  found <= '0'; -- TODO

end architecture rtl;
