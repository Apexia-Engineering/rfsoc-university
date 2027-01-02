-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- mult_core: stands in for a vendor's multiplier IP. Do not edit it: you cannot
-- edit real IP either. p is a times b, LATENCY clocks later, with no valid bit
-- and no reset, like many cores of this kind. RFSoC University, F6 module 6.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity mult_core is
  generic (
    LATENCY : positive := 3
  );
  port (
    clk : in    std_logic;
    a   : in    std_logic_vector(15 downto 0);
    b   : in    std_logic_vector(15 downto 0);
    p   : out   std_logic_vector(31 downto 0)
  );
end entity mult_core;

architecture model of mult_core is

  type pipe_t is array(1 to LATENCY) of signed(31 downto 0);

  signal pipe : pipe_t := (others => (others => '0'));

begin

  process (clk)
  begin

    if rising_edge(clk) then
      pipe(1) <= signed(a) * signed(b);

      for i in 2 to LATENCY loop

        pipe(i) <= pipe(i - 1);

      end loop;

    end if;

  end process;

  p <= std_logic_vector(pipe(LATENCY));

end architecture model;
