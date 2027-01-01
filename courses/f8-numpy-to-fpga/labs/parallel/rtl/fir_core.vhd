-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_core: the arithmetic of the 31-tap filter without its delay line. Give it
-- a window of 31 samples and it returns one output 7 clocks later. These are
-- steps 2 to 4 of fir_pipe, moved into a block so that several can work side by
-- side on different windows.
-- RFSoC University, F8 module 6.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_coefs_pkg.all;

entity fir_core is
  port (
    clk    : in    std_logic;
    window : in    std_logic_vector(N_TAPS * 16 - 1 downto 0); -- newest sample in the low bits
    y      : out   signed(15 downto 0)
  );
end entity fir_core;

architecture rtl of fir_core is

  constant LEVELS : integer := 5; -- 2**5 = 32 leaves hold 31 products
  constant LEAVES : integer := 2 ** LEVELS;
  constant HALF   : integer := 2 ** (SHIFT - 1);

  subtype acc_t is signed(ACC_BITS - 1 downto 0);

  type level_t is array(0 to LEAVES - 1) of acc_t;

  type tree_t is array(0 to LEVELS) of level_t;

  signal sum     : tree_t;
  signal rounded : acc_t;

begin

  g_product : for k in 0 to LEAVES - 1 generate

    g_tap : if k < N_TAPS generate

      process (clk)
      begin

        if rising_edge(clk) then
          sum(0)(k) <= resize(signed(window(16 * k + 15 downto 16 * k)) * to_signed(COEF(k), H_BITS), ACC_BITS);
        end if;

      end process;

    else generate

      sum(0)(k) <= (others => '0');

    end generate g_tap;

  end generate g_product;

  g_level : for l in 0 to LEVELS - 1 generate

    g_adder : for i in 0 to LEAVES / 2 ** (l + 1) - 1 generate

      process (clk)
      begin

        if rising_edge(clk) then
          sum(l + 1)(i) <= sum(l)(2 * i) + sum(l)(2 * i + 1);
        end if;

      end process;

    end generate g_adder;

  end generate g_level;

  rounded <= shift_right(sum(LEVELS)(0) + HALF, SHIFT);

  clamp : process (clk)
  begin

    if rising_edge(clk) then
      if rounded > 32767 then
        y <= to_signed(32767, 16);
      elsif rounded < -32768 then
        y <= to_signed(-32768, 16);
      else
        y <= rounded(15 downto 0);
      end if;
    end if;

  end process clamp;

end architecture rtl;
