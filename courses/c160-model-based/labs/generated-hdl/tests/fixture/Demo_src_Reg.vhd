-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- A few lines in the layout HDL Coder uses, for testing inventory.py. Written by hand.
LIBRARY IEEE;
USE IEEE.std_logic_1164.ALL;

ENTITY Demo_src_Reg IS
  PORT( clk                               :   IN    std_logic;
        enb                               :   IN    std_logic;
        d                                 :   IN    std_logic_vector(33 DOWNTO 0);  -- sfix34_En29
        q                                 :   OUT   std_logic_vector(33 DOWNTO 0)  -- sfix34_En29
        );
END Demo_src_Reg;

ARCHITECTURE rtl OF Demo_src_Reg IS

BEGIN
  reg_process : PROCESS (clk)
  BEGIN
    IF clk'EVENT AND clk = '1' THEN
      IF enb = '1' THEN
        q <= d;
      END IF;
    END IF;
  END PROCESS reg_process;

END rtl;
