-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- delay_line: din comes out STAGES clock cycles later.
-- RFSoC University, F2 module 12. Given: a for ... generate makes one
-- flip-flop per stage, however many STAGES you ask for.

library ieee;
use ieee.std_logic_1164.all;

entity delay_line is
  generic (
    STAGES : positive := 4
  );
  port (
    clk  : in    std_logic;
    din  : in    std_logic;
    dout : out   std_logic
  );
end entity delay_line;

architecture rtl of delay_line is

  -- tap(0) is the input; tap(i) is the output of stage i.
  signal tap : std_logic_vector(0 to STAGES);

begin

  tap(0) <= din;

  stage : for i in 1 to STAGES generate

    process (clk)
    begin

      if rising_edge(clk) then
        tap(i) <= tap(i - 1);
      end if;

    end process;

  end generate stage;

  dout <= tap(STAGES);

end architecture rtl;
