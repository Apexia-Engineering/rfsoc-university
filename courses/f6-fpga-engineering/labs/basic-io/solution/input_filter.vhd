-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- input_filter: a clean level from a slow, noisy pin. RFSoC University, F6 module 10
-- (reference answer).
--
-- The pin is synchronized, then looked at once per tick. q changes only after
-- SAMPLES looks in a row disagree with it, so anything shorter is ignored.
-- rise is high for one clock when q goes from 0 to 1.

library ieee;
use ieee.std_logic_1164.all;

entity input_filter is
  generic (
    SAMPLES : positive := 8
  );
  port (
    clk  : in    std_logic;
    tick : in    std_logic; -- look at the pin now
    pin  : in    std_logic; -- asynchronous
    q    : out   std_logic;
    rise : out   std_logic
  );
end entity input_filter;

architecture rtl of input_filter is

  signal sync   : std_logic_vector(1 downto 0)   := "00";
  signal count  : natural range 0 to SAMPLES - 1 := 0;
  signal q_r    : std_logic                      := '0';
  signal rise_r : std_logic                      := '0';

  attribute async_reg : string;
  attribute async_reg of sync : signal is "TRUE";

begin

  process (clk)
  begin

    if rising_edge(clk) then
      sync   <= sync(0) & pin;
      rise_r <= '0';
      if tick = '1' then
        if sync(1) = q_r then
          count <= 0;
        elsif count = SAMPLES - 1 then
          count  <= 0;
          q_r    <= sync(1);
          rise_r <= sync(1);
        else
          count <= count + 1;
        end if;
      end if;
    end if;

  end process;

  q    <= q_r;
  rise <= rise_r;

end architecture rtl;
