-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- A few lines in the layout HDL Coder uses, for testing inventory.py. Written by hand.
LIBRARY IEEE;
USE IEEE.std_logic_1164.ALL;
USE IEEE.numeric_std.ALL;

ENTITY Demo_src_Top IS
  PORT( clk                               :   IN    std_logic;
        clk_enable                        :   IN    std_logic;
        a                                 :   IN    std_logic_vector(15 DOWNTO 0);  -- sfix16_En15
        y                                 :   OUT   std_logic_vector(33 DOWNTO 0)  -- sfix34_En29
        );
END Demo_src_Top;

ARCHITECTURE rtl OF Demo_src_Top IS

  COMPONENT Demo_src_Mult
    PORT( clk                             :   IN    std_logic;
          enb                             :   IN    std_logic;
          a                               :   IN    std_logic_vector(15 DOWNTO 0);  -- sfix16_En15
          p                               :   OUT   std_logic_vector(33 DOWNTO 0)  -- sfix34_En29
          );
  END COMPONENT;

  FOR ALL : Demo_src_Mult
    USE ENTITY work.Demo_src_Mult(rtl);

  SIGNAL enb                              : std_logic;
  SIGNAL p0, p1                           : std_logic_vector(33 DOWNTO 0);  -- ufix34

BEGIN
  u_Mult_0 : Demo_src_Mult
    PORT MAP( clk => clk, enb => enb, a => a, p => p0 );

  u_Mult_1 : Demo_src_Mult
    PORT MAP( clk => clk, enb => enb, a => p0(15 DOWNTO 0), p => p1 );

  enb <= clk_enable;

  y <= p1;

END rtl;
