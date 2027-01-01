-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- fir_pipe: the 31-tap low-pass filter of fir_coefs_pkg, one sample per clock.
-- Every step has its own register, so a result takes 8 clocks to come out and a
-- new one starts on every clock. There is no ready: like an ADC, the source
-- cannot be told to wait. Gaps in s_valid are fine.
-- RFSoC University, F8 modules 5 and 6.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.fir_coefs_pkg.all;

entity fir_pipe is
  generic (
    X_BITS : integer := 16;
    Y_BITS : integer := 16
  );
  port (
    clk     : in    std_logic;
    rst     : in    std_logic; -- synchronous, active high
    s_valid : in    std_logic;
    s_data  : in    signed(X_BITS - 1 downto 0);
    m_valid : out   std_logic;
    m_data  : out   signed(Y_BITS - 1 downto 0)
  );
end entity fir_pipe;

architecture rtl of fir_pipe is

  constant LEVELS  : integer := 5;          -- 2**5 = 32 leaves hold 31 products
  constant LEAVES  : integer := 2 ** LEVELS;
  constant LATENCY : integer := LEVELS + 3; -- taps, products, 5 levels, rounding
  constant TOP     : integer := 2 ** (Y_BITS - 1) - 1;
  constant BOT     : integer := -2 ** (Y_BITS - 1);
  constant HALF    : integer := 2 ** (SHIFT - 1);

  subtype acc_t is signed(ACC_BITS - 1 downto 0);

  type tap_array_t is array(0 to N_TAPS - 1) of signed(X_BITS - 1 downto 0);

  type level_t is array(0 to LEAVES - 1) of acc_t;

  type tree_t is array(0 to LEVELS) of level_t;

  signal tap     : tap_array_t;
  signal sum     : tree_t;
  signal rounded : acc_t;
  signal valid   : std_logic_vector(LATENCY - 1 downto 0);

begin

  -- 1. The delay line moves only when a sample arrives.
  delay_line : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        tap <= (others => (others => '0'));
      elsif s_valid = '1' then
        tap <= s_data & tap(0 to N_TAPS - 2);
      end if;
    end if;

  end process delay_line;

  -- 2. All 31 products at once. A full product is as wide as both inputs together.

  g_product : for k in 0 to LEAVES - 1 generate

    g_tap : if k < N_TAPS generate

      process (clk)
      begin

        if rising_edge(clk) then
          sum(0)(k) <= resize(tap(k) * to_signed(COEF(k), H_BITS), ACC_BITS);
        end if;

      end process;

    else generate

      sum(0)(k) <= (others => '0');

    end generate g_tap;

  end generate g_product;

  -- 3. Add in pairs: 32 values become 16, then 8, 4, 2 and 1.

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

  -- 4. Round to nearest, then clamp to the output's range.
  rounded <= shift_right(sum(LEVELS)(0) + HALF, SHIFT);

  clamp : process (clk)
  begin

    if rising_edge(clk) then
      if rounded > TOP then
        m_data <= to_signed(TOP, Y_BITS);
      elsif rounded < BOT then
        m_data <= to_signed(BOT, Y_BITS);
      else
        m_data <= rounded(Y_BITS - 1 downto 0);
      end if;
    end if;

  end process clamp;

  -- The valid bit walks through as many registers as its sample does.
  valid_line : process (clk)
  begin

    if rising_edge(clk) then
      if rst = '1' then
        valid <= (others => '0');
      else
        valid <= valid(LATENCY - 2 downto 0) & s_valid;
      end if;
    end if;

  end process valid_line;

  m_valid <= valid(LATENCY - 1);

end architecture rtl;
