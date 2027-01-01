-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- A few lines in the layout HDL Coder uses, for testing inventory.py. Written by hand.
LIBRARY IEEE;
USE IEEE.std_logic_1164.ALL;
USE IEEE.numeric_std.ALL;

ENTITY Demo_src_Mult IS
  PORT( clk                               :   IN    std_logic;
        enb                               :   IN    std_logic;
        a                                 :   IN    std_logic_vector(15 DOWNTO 0);  -- sfix16_En15
        p                                 :   OUT   std_logic_vector(33 DOWNTO 0)  -- sfix34_En29
        );
END Demo_src_Mult;

ARCHITECTURE rtl OF Demo_src_Mult IS

  COMPONENT Demo_src_Reg
    PORT( clk                             :   IN    std_logic;
          enb                             :   IN    std_logic;
          d                               :   IN    std_logic_vector(33 DOWNTO 0);  -- sfix34_En29
          q                               :   OUT   std_logic_vector(33 DOWNTO 0)  -- sfix34_En29
          );
  END COMPONENT;

  FOR ALL : Demo_src_Reg
    USE ENTITY work.Demo_src_Reg(rtl);

  SIGNAL a_signed                         : signed(15 DOWNTO 0);  -- sfix16_En15
  SIGNAL coeff                            : signed(17 DOWNTO 0) := to_signed(1234, 18);  -- sfix18_En14
  SIGNAL prod                             : signed(33 DOWNTO 0);  -- sfix34_En29

BEGIN
  a_signed <= signed(a);

  mult_process : PROCESS (clk)
  BEGIN
    IF clk'EVENT AND clk = '1' THEN
      IF enb = '1' THEN
        prod <= a_signed * coeff;
      END IF;
    END IF;
  END PROCESS mult_process;

  u_Reg : Demo_src_Reg
    PORT MAP( clk => clk, enb => enb, d => std_logic_vector(prod), q => p );

END rtl;
