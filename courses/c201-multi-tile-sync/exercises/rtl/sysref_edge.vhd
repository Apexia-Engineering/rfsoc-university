-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- sysref_edge: the capture chain of labs/sysref-capture with one clock instead of two, and a reset.
-- RFSoC University, 201 module 2. tools/check_waves.py simulates this file to prove the answer to
-- the sysref-edge timing puzzle.

library ieee;
  use ieee.std_logic_1164.all;

entity sysref_edge is
  port (
    clk         : in    std_logic;
    rst         : in    std_logic;
    sysref_in   : in    std_logic;
    user_sysref : out   std_logic;
    sysref_rise : out   std_logic
  );
end entity sysref_edge;

architecture rtl of sysref_edge is

  signal captured : std_logic;
  signal user     : std_logic;
  signal last     : std_logic;

begin

  chain : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        captured <= '0';
        user     <= '0';
        last     <= '0';
      else
        captured <= sysref_in;
        user     <= captured;
        last     <= user;
      end if;
    end if;

  end process chain;

  user_sysref <= user;
  sysref_rise <= user and not last;

end architecture rtl;
