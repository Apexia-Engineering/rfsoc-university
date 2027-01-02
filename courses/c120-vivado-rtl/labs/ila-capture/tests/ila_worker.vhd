-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- A stand-in for AMD's ILA with the same ports. The testbench samples the probes itself.

library ieee;
  use ieee.std_logic_1164.all;

entity ila_worker is
  port (
    clk    : in    std_logic;
    probe0 : in    std_logic_vector(0 downto 0);
    probe1 : in    std_logic_vector(9 downto 0);
    probe2 : in    std_logic_vector(31 downto 0);
    probe3 : in    std_logic_vector(0 downto 0);
    probe4 : in    std_logic_vector(9 downto 0)
  );
end entity ila_worker;

architecture sim of ila_worker is

begin

end architecture sim;
